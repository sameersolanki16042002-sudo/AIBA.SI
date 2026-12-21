import os,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
import pandas as pd
import numpy as np
from aiba import fundamentals as f, company, sources, app, updates
from fastapi.testclient import TestClient

class Checks(unittest.TestCase):
    def test_blocks(self):
        df=pd.DataFrame({pd.Timestamp('2025-03-31'):[100,20,np.nan]},index=['TotalRevenue','NetIncome','DilutedEPS'])
        rows=f.block(df,'income'); self.assertEqual(rows[0]['NetIncome'],20);self.assertIsNone(rows[0]['DilutedEPS'])
        self.assertAlmostEqual(f.ratios({'income':rows})[0]['net_margin'],.2)
        self.assertIsNone(f.ratio(1,-2))
    def test_api(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sources,'DATA',Path(tmp)),patch.object(app,'DB',Path(tmp)/'a.db'),patch.object(app,'TOKEN','private'),patch.object(company,'attempt_price',return_value=(None,None)),patch.object(updates,'get_market',return_value={'status':'unavailable','market':{'status':'unavailable'},'feeds':[]}),patch.object(updates,'company_news',return_value=[]),patch.object(f,'fetch',return_value={'info':{},'sections':{},'errors':{'provider':'Unavailable'}}):
            c=TestClient(app.app)
            self.assertEqual(c.post('/api/company',json={'query':'TCS'}).status_code,401)
            headers={'x-aiba-token':'private'}
            payload={'symbol':'TCS.NS','source':'SYNTHETIC TEST ONLY','basis':'consolidated','csv':'period,TotalRevenue,NetIncome,TotalDebt,StockholdersEquity\n2024-03-31,100,20,40,80'}
            x=c.post('/api/financial-import',headers=headers,json=payload);self.assertEqual(x.status_code,200,x.text)
            y=c.post('/api/company',headers=headers,json={'query':'TCS'});self.assertEqual(y.status_code,200,y.text)
            report=y.json();self.assertIsNone(report['stats']);self.assertEqual(report['fundamentals']['status'],'unavailable');self.assertEqual(report['imported_financials']['ratios'][0]['debt_equity'],.5)
            self.assertEqual(c.get('/api/history',headers=headers).json()[0]['symbol'],'TCS.NS')
            self.assertEqual(c.get('/api/export',headers=headers).json()['reports'][0]['kind'],'company')
    def test_performance(self):
        d=pd.DataFrame({'close':[100,200]},index=pd.to_datetime(['2015-12-01','2025-12-01']))
        self.assertEqual(company.performance(d)[0]['years'],10)
    def test_refresh_stale(self):
        d=pd.DataFrame({'close':[10]},index=pd.to_datetime(['2000-01-01']))
        with patch.object(sources,'get_prices',return_value=(d,{'source':'test'})):
            self.assertEqual(updates.market_prices()['status'],'stale')
if __name__=='__main__': unittest.main(verbosity=2)
