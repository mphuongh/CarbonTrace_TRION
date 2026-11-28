from carbontrace.data import normalize
from carbontrace.reconcile import reconcile

def make(project='P1',issued='100',retired='35',unit='tCO2e'):
    return dict(source_id='DEMO',registry='ACR',project_id=project,vintage='2024', unit=unit,issued=issued,retired=retired,status='Issued')

def test_eligibility_and_determinism():
    rows=[make(),make('P2','20','30'),make('P3','0','0'),make('P4',unit='kgCO2e'),make()]
    a,b=normalize(rows,'abc');a2,b2=normalize(rows,'abc')
    assert a==a2 and b==b2 and len(a)==1
    assert {'E03','E06','E02','E07'} <= set('|'.join(x['reason_codes'] for x in b).split('|'))

def test_event_reconciliation():
    m=[dict(token_id='1',project_id='P1',issued=100,retired=35)]
    events=[dict(chain_id='1',tx_hash='A',log_index=0,token_id='1',kind='issue',amount=100,**{'from':'0x0','to':'X'}),
            dict(chain_id='1',tx_hash='B',log_index=0,token_id='1',kind='retire',amount=35,**{'from':'X','to':'0x0'})]
    assert reconcile(m,events+events)[0]['passed']==1
    assert reconcile(m,events[:1])[0]['passed']==0
