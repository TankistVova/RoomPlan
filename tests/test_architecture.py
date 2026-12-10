import unittest
import tempfile
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from services.geometry import app as geometry
from services.materials import app as materials
from services.cost import app as cost
from services import weather

GLASS = {'windows':[{'width':1,'height':1.5,'count':2,'panes':2,'thickness_mm':4}]}

class ArchitectureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        setting = patch.dict('os.environ', {'ROOMPLAN_DATA_DIR': directory.name})
        setting.start()
        self.addCleanup(setting.stop)
        self.g,self.m,self.c=map(TestClient,[geometry,materials,cost])
        weather._cache.clear()

    def test_glass_area_mass(self):
        result=self.g.post('/geometry/glass',json=GLASS).json()
        self.assertEqual(result['glazing_area'],3)
        self.assertEqual(result['glass_area'],6)
        self.assertAlmostEqual(result['glass_volume'],.024)
        self.assertEqual(result['glass_mass_kg'],60)

    def test_large_valid_price_does_not_overflow_decimal(self):
        response=self.c.post('/cost/calculate',json={'packages':10**18,'price_per_package':10**12,'discount_percent':5})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['total'],9.5e29)

    def test_manual_heat_loss_counts_glazing_once(self):
        response=self.g.post('/geometry/thermal',json={'glass':GLASS,'weather':{'source':'manual','outdoor_temperature':-10},'indoor_temperature':22,'u_value':1.4})
        self.assertEqual(response.status_code,200)
        self.assertAlmostEqual(response.json()['heat_loss_w'],134.4)
        self.assertEqual(response.json()['weather']['source'],'manual')

    def test_warm_weather_has_gain_not_negative_loss(self):
        result=self.g.post('/geometry/thermal',json={'glass':GLASS,'weather':{'source':'manual','outdoor_temperature':30}}).json()
        self.assertEqual(result['heat_loss_w'],0)
        self.assertGreater(result['heat_gain_w'],0)

    def test_invalid_glass_and_weather(self):
        cases=[('/geometry/glass',{'windows':[]}),('/geometry/glass',{'windows':[{'width':1,'height':2,'count':1.5}]}),
               ('/geometry/glass',{'windows':[{'width':0,'height':2}]}),
               ('/geometry/thermal',{'glass':GLASS,'weather':{'source':'open-meteo'}}),
               ('/geometry/thermal',{'glass':GLASS,'weather':{'source':'manual'}}),
               ('/geometry/thermal',{'glass':GLASS,'weather':{'source':'open-meteo','latitude':91,'longitude':0}})]
        for path,payload in cases:
            with self.subTest(payload=payload):self.assertEqual(self.g.post(path,json=payload).status_code,422)

    def test_real_external_adapter_and_cache_with_mock_transport(self):
        requests=[]
        async def get(client,url,**kwargs):
            requests.append((url,kwargs.get('params')))
            if 'geocoding' in url:
                return httpx.Response(200,json={'results':[{'name':'Москва','country':'Россия','latitude':55.75,'longitude':37.62}]},request=httpx.Request('GET',url))
            return httpx.Response(200,json={'current':{'temperature_2m':-10,'time':'2026-11-17T12:00'},'timezone':'Europe/Moscow'},request=httpx.Request('GET',url))
        with patch('httpx.AsyncClient.get',new=get):
            cities=self.g.get('/geometry/locations?q=Москва')
            self.assertEqual(cities.status_code,200)
            self.assertEqual(cities.json()['locations'][0]['name'],'Москва')
            payload={'glass':GLASS,'weather':{'source':'open-meteo','latitude':55.75,'longitude':37.62}}
            first=self.g.post('/geometry/thermal',json=payload)
            second=self.g.post('/geometry/thermal',json=payload)
        self.assertEqual(first.status_code,200)
        self.assertAlmostEqual(first.json()['heat_loss_w'],134.4)
        self.assertFalse(first.json()['weather']['cached'])
        self.assertTrue(second.json()['weather']['cached'])
        self.assertEqual(len(requests),2)
        self.assertEqual(requests[0][1]['language'],'ru')

    def test_external_failure_requires_explicit_fallback(self):
        async def unavailable(*args,**kwargs):raise httpx.ConnectError('offline')
        payload={'glass':GLASS,'weather':{'source':'open-meteo','latitude':55,'longitude':37}}
        with patch('httpx.AsyncClient.get',new=unavailable):
            self.assertEqual(self.g.post('/geometry/thermal',json=payload).status_code,503)
            payload['weather']['fallback_temperature']=-10
            response=self.g.post('/geometry/thermal',json=payload)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['weather']['source'],'manual-fallback')
            self.assertTrue(response.json()['weather']['warning'])
            self.assertEqual(self.g.post('/geometry/calculate',json={'length':5,'width':4}).status_code,200)

    def test_malformed_weather_is_not_displayed_as_success(self):
        async def malformed(*args,**kwargs):return ({'current':{'temperature_2m':None}},False)
        with patch('services.weather.external_json',new=malformed):
            response=self.g.post('/geometry/thermal',json={'glass':GLASS,'weather':{'source':'open-meteo','latitude':55,'longitude':37}})
        self.assertEqual(response.status_code,502)

    def test_all_internal_routes_and_no_recursion(self):
        paths=[]
        original=httpx.AsyncClient
        apps={8001:geometry,8002:materials,8003:cost}
        async def route(request):
            paths.append((request.url.port,request.url.path))
            self.assertLessEqual(len(paths),5,'Recursive service calls')
            async with original(transport=httpx.ASGITransport(app=apps[request.url.port]),base_url=str(request.url.copy_with(path='/'))) as client:
                return await client.request(request.method,str(request.url),content=request.content,headers={'Content-Type':'application/json'})
        def factory(*args,**kwargs):return original(transport=httpx.MockTransport(route),timeout=8)
        with patch('httpx.AsyncClient',side_effect=factory):
            response=self.g.post('/geometry/glazing-estimate',json={'glass':GLASS,'coverage_per_package':3,'price_per_package':1200,'discount_percent':5})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['materials']['packages'],3)
            self.assertEqual(response.json()['cost']['total'],3420)
            self.assertEqual(paths,[(8003,'/cost/from-materials'),(8002,'/materials/calculate')])
            paths.clear()
            response=self.m.post('/materials/from-room',json={'room':{'length':5,'width':4}})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(paths,[(8001,'/geometry/calculate')])
            paths.clear()
            response=self.c.post('/cost/estimate',json={'materials':{'room':{'length':5,'width':4}},'discount_percent':5})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['cost']['total'],10260)
            self.assertEqual(paths,[(8002,'/materials/from-room'),(8001,'/geometry/calculate')])

    def test_distinct_frontends(self):
        for client,title in [(self.g,'Геометрия и окна'),(self.m,'Материалы'),(self.c,'Стоимость')]:
            response=client.get('/')
            self.assertIn(title,response.text)
            self.assertEqual(client.get('/assets/app.js').status_code,200)
        self.assertNotEqual(self.g.get('/assets/app.js').text,self.m.get('/assets/app.js').text)

    def test_glazing_dependency_failure_does_not_break_local_geometry(self):
        async def unavailable(*args,**kwargs):raise httpx.ConnectError('offline')
        with patch('httpx.AsyncClient.post',new=unavailable):
            self.assertEqual(self.g.post('/geometry/glazing-estimate',json={'glass':GLASS}).status_code,503)
            self.assertEqual(self.g.post('/geometry/glass',json=GLASS).status_code,200)

if __name__=='__main__':unittest.main()
