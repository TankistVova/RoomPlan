import tempfile
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from services.geometry import app as geometry
from services.materials import app as materials
from services.cost import app as cost
from services import storage

class SavedDataTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        setting=patch.dict('os.environ',{'ROOMPLAN_DATA_DIR':folder.name})
        setting.start();self.addCleanup(setting.stop)
        self.g,self.m,self.c=map(TestClient,[geometry,materials,cost])
        self.calls=[]
        original=httpx.AsyncClient
        self.original_async_client=original
        apps={8001:geometry,8002:materials,8003:cost}
        async def route(request):
            self.calls.append((request.method,request.url.port,request.url.path))
            self.assertLess(len(self.calls),30)
            async with original(transport=httpx.ASGITransport(app=apps[request.url.port])) as client:
                return await client.request(request.method,str(request.url),content=request.content,headers={'Content-Type':'application/json'})
        def factory(*args,**kwargs):return original(transport=httpx.MockTransport(route),timeout=8)
        proxy=patch('httpx.AsyncClient',side_effect=factory)
        proxy.start();self.addCleanup(proxy.stop)

    def test_fetch_saved_results_without_dimensions_or_counts(self):
        first=self.g.post('/geometry/calculate',json={'length':6,'width':4}).json()
        geometry_id=first['record_id']
        self.assertEqual(self.m.get('/materials/geometry').json()['records'][0]['id'],geometry_id)
        self.calls.clear()
        second=self.m.post('/materials/from-saved',json={'geometry_id':geometry_id,'surface':'floor','coverage_per_package':2.5,'waste_percent':10})
        self.assertEqual(second.status_code,200,second.text)
        result=second.json()
        self.assertEqual(result['materials']['area'],24)
        self.assertEqual(result['materials']['packages'],11)
        self.assertEqual(self.calls,[('GET',8001,f'/geometry/calculations/{geometry_id}')])
        material_id=result['materials']['record_id']
        self.assertEqual(self.c.get('/cost/materials').json()['records'][0]['id'],material_id)
        self.calls.clear()
        third=self.c.post('/cost/from-saved',json={'materials_id':material_id,'price_per_package':1200,'discount_percent':5})
        self.assertEqual(third.status_code,200,third.text)
        self.assertEqual(third.json()['cost']['total'],12540)
        self.assertEqual(self.calls,[('GET',8002,f'/materials/calculations/{material_id}')])
        cost_id=third.json()['cost']['record_id']
        self.calls.clear()
        first_again=self.g.get(f'/geometry/quotes/{cost_id}')
        self.assertEqual(first_again.status_code,200)
        self.assertEqual(first_again.json()['cost']['total'],12540)
        self.assertEqual(self.calls,[('GET',8003,f'/cost/calculations/{cost_id}')])

    def test_missing_records_are_404_and_lists_start_empty(self):
        self.assertEqual(self.m.get('/materials/geometry').json()['records'],[])
        self.assertEqual(self.c.get('/cost/materials').json()['records'],[])
        self.assertEqual(self.g.get('/geometry/quotes').json()['records'],[])
        self.assertEqual(self.m.post('/materials/from-saved',json={'geometry_id':'00000000-0000-0000-0000-000000000000'}).status_code,404)
        self.assertEqual(self.c.post('/cost/from-saved',json={'materials_id':'00000000-0000-0000-0000-000000000000'}).status_code,404)
        self.assertEqual(self.c.post('/cost/from-saved',json={'materials_id':'../health'}).status_code,422)

    def test_glass_record_is_fetched_and_surface_validated(self):
        first=self.g.post('/geometry/glass',json={'windows':[{'width':1,'height':1.5,'count':2,'panes':2}]}).json()
        payload={'geometry_id':first['record_id'],'surface':'glass','material_type':'glass','coverage_per_package':3,'waste_percent':10}
        result=self.m.post('/materials/from-saved',json=payload)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()['materials']['packages'],3)
        payload['surface']='floor'
        self.assertEqual(self.m.post('/materials/from-saved',json=payload).status_code,422)

    def test_records_survive_new_clients_and_preserve_original_snapshot(self):
        first=self.g.post('/geometry/calculate',json={'length':5,'width':4}).json()
        self.g.post('/geometry/calculate',json={'length':10,'width':10})
        reopened=TestClient(geometry).get('/geometry/calculations/'+first['record_id']).json()
        self.assertEqual(reopened['result']['floor_area'],20)
        self.assertEqual(storage.get('geometry',first['record_id'])['input']['length'],5)
        self.assertEqual(len(storage.list_records('geometry')),2)
        self.assertEqual(storage.list_records('materials'),[])

    def test_dependency_failure_does_not_reuse_local_or_fake_values(self):
        async def offline(*args,**kwargs):raise httpx.ConnectError('offline')
        with patch.object(self.original_async_client,'get',new=offline):
            self.assertEqual(self.m.get('/materials/geometry').status_code,503)
            self.assertEqual(self.c.post('/cost/from-saved',json={'materials_id':'00000000-0000-0000-0000-000000000000'}).status_code,503)
        self.assertEqual(self.m.post('/materials/calculate',json={'area':20}).status_code,200)

if __name__=='__main__':unittest.main()
