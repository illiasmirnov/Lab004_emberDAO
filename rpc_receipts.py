"""Read-only Ethereum JSON-RPC receipt collector. No private keys or transactions."""
import argparse,csv,json,statistics,urllib.request
from datetime import datetime
from pathlib import Path
def rpc(url,method,params):
    req=urllib.request.Request(url,data=json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=20) as response:
        result=json.load(response)
    if 'error' in result: raise RuntimeError(result['error'])
    return result['result']
def timestamp(x): return datetime.fromisoformat(x.replace('Z','+00:00'))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rpc',required=True);p.add_argument('--manifest',required=True);p.add_argument('--out',default='results/ethereum.json');p.add_argument('--network',required=True);a=p.parse_args()
    chain=int(rpc(a.rpc,'eth_chainId',[]),16); results=[]
    with open(a.manifest,encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            tx=row['tx_hash']; receipt=rpc(a.rpc,'eth_getTransactionReceipt',[tx])
            if not receipt: results.append({'tx_hash':tx,'status':'pending'});continue
            detail=rpc(a.rpc,'eth_getTransactionByHash',[tx]);gas=int(receipt['gasUsed'],16);price=int(receipt.get('effectiveGasPrice','0x0'),16)
            elapsed=None
            if row.get('sent_at') and row.get('observed_at'):
                elapsed=(timestamp(row['observed_at'])-timestamp(row['sent_at'])).total_seconds()
                if elapsed<0: raise ValueError('observed_at precedes sent_at')
            results.append({'tx_hash':tx,'group':row.get('group','default'),'record_count':row.get('record_count',''),'status':'success' if int(receipt['status'],16)==1 else 'reverted','gas_used':gas,'input_bytes':len(bytes.fromhex(detail['input'][2:])),'effective_gas_price_wei':price,'cost_wei':gas*price,'observed_latency_s':elapsed})
    groups={}
    for r in results:
        if r['status']=='success': groups.setdefault(r['group'],[]).append(r)
    summaries={}
    for k,rows in groups.items():
        v=[r['observed_latency_s'] for r in rows if r['observed_latency_s'] is not None]
        g=[r['gas_used'] for r in rows]
        summaries[k]={'n_gas':len(g),'mean_gas':statistics.mean(g),'sd_gas':statistics.stdev(g) if len(g)>1 else None,'n_latency':len(v),'mean_latency_s':statistics.mean(v) if v else None,'sd_latency_s':statistics.stdev(v) if len(v)>1 else None,'latency_samples_s':v,'meets_five_gas':len(g)>=5,'meets_five_latency':len(v)>=5}
    out={'source':'actual RPC receipts and user-recorded observation timestamps','network':a.network,'chain_id':chain,'rows':results,'groups':summaries,'note':'Observed latency depends on client polling interval. Gas cost excludes possible L2 data fee.'}
    path=Path(a.out);path.parent.mkdir(exist_ok=True,parents=True);path.write_text(json.dumps(out,indent=2),encoding='utf-8'); print(path)
if __name__=='__main__': main()
