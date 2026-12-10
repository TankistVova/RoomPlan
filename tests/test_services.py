import unittest
import tempfile
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from services.geometry import app as geometry_app
from services.materials import app as materials_app
from services.cost import app as cost_app

class Tests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        setting = patch.dict('os.environ', {'ROOMPLAN_DATA_DIR': directory.name})
        setting.start()
        self.addCleanup(setting.stop)
        self.g = TestClient(geometry_app)
        self.m = TestClient(materials_app)
        self.c = TestClient(cost_app)

    def test_geometry_and_openings(self):
        result = self.g.post('/geometry/calculate', json={'length':5,'width':4,'height':3,'openings_area':4}).json()
        self.assertEqual(result['floor_area'],20)
        self.assertEqual(result['walls_area'],50)
        self.assertEqual(result['perimeter'],18)

    def test_packages_and_rounding(self):
        for area,coverage,waste,expected in [(20,2.5,10,9),(20,2.5,0,8),(0,2.5,10,0),(0.3,0.1,0,3)]:
            r=self.m.post('/materials/calculate',json={'area':area,'coverage_per_package':coverage,'waste_percent':waste})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()['packages'],expected)

    def test_price_discount_budget(self):
        r=self.c.post('/cost/calculate',json={'packages':9,'price_per_package':1200,'discount_percent':5,'labor_cost':500,'delivery_cost':200,'budget':10000}).json()
        self.assertEqual(r['materials_cost'],10260)
        self.assertEqual(r['total'],10960)
        self.assertEqual(r['budget_remaining'],-960)
        self.assertFalse(r['within_budget'])

    def test_invalid_inputs(self):
        cases=[(self.g,'/geometry/calculate',{'length':-1,'width':4}),(self.g,'/geometry/calculate',{'length':1,'width':1,'openings_area':100}),
               (self.m,'/materials/calculate',{'area':20,'coverage_per_package':0}),(self.m,'/materials/calculate',{'area':-1}),
               (self.c,'/cost/calculate',{'packages':1.5}),(self.c,'/cost/calculate',{'packages':1,'discount_percent':101}),
               (self.c,'/cost/calculate',{'packages':1,'price_per_package':-1})]
        for client,path,data in cases:
            with self.subTest(path=path,data=data):self.assertEqual(client.post(path,json=data).status_code,422)

    def test_unavailable_dependency_and_independent_method(self):
        async def unavailable(*args,**kwargs):raise httpx.ConnectError('offline')
        with patch('httpx.AsyncClient.post',new=unavailable):
            r=self.c.post('/cost/estimate',json={'materials':{'room':{'length':5,'width':4}}})
            self.assertEqual(r.status_code,503)
            self.assertIn('недоступен',r.json()['detail'])
            self.assertEqual(self.c.post('/cost/calculate',json={'packages':9}).status_code,200)

    def test_page_and_api_docs(self):
        self.assertEqual(self.c.get('/').status_code,200)
        self.assertEqual(self.c.get('/assets/app.js').status_code,200)
        for client in [self.g,self.m,self.c]:
            self.assertEqual(client.get('/').status_code,200)
            self.assertEqual(client.get('/static/common.js').status_code,200)
            self.assertEqual(client.get('/docs').status_code,200)
            self.assertEqual(client.get('/health').status_code,200)

if __name__=='__main__':unittest.main()
