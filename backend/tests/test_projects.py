import os
import tempfile
import unittest
from copy import deepcopy
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.bridge import demo_snapshot

class TestProjects(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"EXCELPILOT_DATA_DIR":self.tmp.name});self.env.start()
        self.c=TestClient(app);self.snap=demo_snapshot();self.pid=self.snap["id"]
        self.url='/api/projects/'+self.pid
    def tearDown(self):
        self.env.stop();self.tmp.cleanup()
    def save(self,rev,snapshot=None,**extras):
        return self.c.put(self.url,json={"snapshot":snapshot or self.snap,"expected_revision":rev,**extras})
    def test_roundtrip_and_restart(self):
        self.assertEqual(self.c.get('/api/projects').json(),{'projects':[]})
        active=self.snap['sheetOrder'][1]
        r=self.save(0,active_sheet=active,warnings=['test'])
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['revision'],1)
        from backend.main import app
        q=TestClient(app).get(self.url).json()
        self.assertEqual(q['snapshot'],self.snap);self.assertEqual(q['active_sheet'],active);self.assertEqual(q['warnings'],['test'])
        self.assertEqual(self.c.get('/api/projects').json()['projects'][0]['name'],self.snap['name'])
    def test_history_and_dedup(self):
        r=self.save(0);self.assertEqual(r.json()['revision'],1)
        self.assertEqual(self.save(0).json()['revision'],1)
        old=deepcopy(self.snap)
        self.snap['name']='第二版'
        self.assertEqual(self.save(1).json()['revision'],2)
        self.assertEqual(self.c.get(self.url+'?revision=1').json()['snapshot'],old)
        self.assertEqual(self.c.get(self.url).json()['snapshot'],self.snap)
        self.assertEqual([x['revision'] for x in self.c.get(self.url+'/revisions').json()['revisions']],[2,1])
    def test_conflict_and_delete(self):
        self.assertEqual(self.save(0).status_code,200)
        self.snap['name']='窗口 A';self.assertEqual(self.save(1).status_code,200)
        b=deepcopy(self.snap);b['name']='窗口 B'
        self.assertEqual(self.save(1,b).status_code,409)
        self.assertEqual(self.c.delete(self.url+'?expected_revision=1').status_code,409)
        self.assertEqual(self.c.get(self.url).json()['snapshot']['name'],'窗口 A')
        self.assertEqual(self.c.delete(self.url+'?expected_revision=2').status_code,200)
        self.assertEqual(self.c.get(self.url).status_code,404)
        self.assertEqual(self.save(2).status_code,409)
    def test_revision_retention(self):
        for i in range(15):
            self.snap['name']=f'第{i+1}版';r=self.save(i);self.assertEqual(r.json()['revision'],i+1)
        self.assertEqual([x['revision'] for x in self.c.get(self.url+'/revisions').json()['revisions']],list(range(15,3,-1)))
        self.assertEqual(self.c.get(self.url+'?revision=3').status_code,404)
    def test_validation(self):
        s=deepcopy(self.snap);s['sheetOrder']=['missing'];self.assertEqual(self.save(0,s).status_code,400)
        self.assertEqual(self.c.put('/api/projects/bad',json={'snapshot':self.snap,'expected_revision':0}).status_code,400)
        self.assertEqual(self.c.put(self.url,content='{}',headers={'content-type':'text/plain'}).status_code,415)
        self.assertEqual(self.c.put(self.url,json={'snapshot':self.snap,'expected_revision':True}).status_code,400)
    def test_quota_rollback(self):
        with patch('backend.projects.MAX_STORAGE',1):
            self.assertEqual(self.save(0).status_code,507)
        self.assertEqual(self.c.get('/api/projects').json(),{'projects':[]})
        self.assertEqual(self.save(0).status_code,200)
        self.snap['name']='新版本'
        with patch('backend.projects.MAX_STORAGE',1):
            self.assertEqual(self.save(1).status_code,507)
        self.assertEqual(self.c.get(self.url).json()['project']['revision'],1)

class TestLauncher(unittest.TestCase):
    def test_bind_held_socket(self):
        from desktop import bind_port
        a,port=bind_port(18765,18795)
        try:
            b,port2=bind_port(port,18795)
            try:self.assertNotEqual(port,port2)
            finally:b.close()
        finally:a.close()
