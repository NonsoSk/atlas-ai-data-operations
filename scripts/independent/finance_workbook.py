"""Recalculate every formula in disposable fixture copies using a second spreadsheet engine."""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import argparse
import hashlib
import json
import math
import shutil
import subprocess

import openpyxl

ROOT=Path(__file__).resolve().parents[2]
BOOK=ROOT/'reports/research/northstar-financial-model.xlsx'
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
CASES=['Baseline','Overtime','Twelve more reviewers','Ten-day extension']


def fixture(dest, scenario, changes):
    """Set only raw inputs in a disposable embedded copy; retain literal formulas and sheet structures."""
    with ZipFile(BOOK) as source, ZipFile(dest,'w') as out:
        for entry in source.infolist():
            data=source.read(entry)
            if entry.filename in ['xl/worksheets/sheet1.xml','xl/worksheets/sheet2.xml']:
                tree=ET.fromstring(data)
                # A native UI edit invalidates every dependent cache. Removing formula
                # caches prevents import/conversion from merely copying stale XLSX values.
                for formula_cell in tree.findall(".//m:c[m:f]",NS):
                    cached=formula_cell.find("m:v",NS)
                    if cached is not None:formula_cell.remove(cached)
                    formula_cell.attrib.pop("t",None)
                edits={'C5':scenario} if entry.filename.endswith('1.xml') else changes
                for address,v in edits.items():
                    cell=tree.find(f".//m:c[@r='{address}']",NS)
                    assert cell is not None,address
                    for child in list(cell):cell.remove(child)
                    cell.attrib.pop('t',None)
                    if isinstance(v,str):
                        cell.set('t','inlineStr')
                        ET.SubElement(ET.SubElement(cell,'{'+NS['m']+'}is'),'{'+NS['m']+'}t').text=v
                    elif v is not None:
                        ET.SubElement(cell,'{'+NS['m']+'}v').text=str(v)
                data=ET.tostring(tree,encoding='utf-8')
            out.writestr(entry,data)


def oracle(inputs, scenario):
    i=CASES.index(scenario) if scenario in CASES else -1
    av={c:inputs[c].value for c in [f'C{j}' for j in range(10,47)]}
    assumptions={'C5':scenario,'D5':i+1}
    for group in [9,15,21]:
        value=av[f'C{group+i+1}'] if i>=0 else None
        assumptions[f'C{group}']=0 if value is None else value
        assumptions[f'D{group}']=None if value is not None else 'Missing selected input'
    fc={}
    for target,source in enumerate([28,9,29,15,30,21,31,32,33,34,35,36,37,38,39,40,41,42,43,44],17):
        addr='C'+str(source)
        fc[target]=assumptions[addr] if addr in assumptions else (av[addr] or 0)
    target,days,contrib,rev,hours,ot,train,mins,mix,skill,attr,rmin,audit,yield_,wage,rwage,bonus,fixed,budget,contract=[fc[j] for j in range(17,37)]
    valid_shared=all(isinstance(av[f'C{r}'],(int,float)) and av[f'C{r}']>=0 for r in range(28,47))
    flags=[i>=0, all(assumptions[f'D{g}'] is None for g in (9,15,21)), valid_shared,
           target>0 and target==int(target) and contrib==int(contrib) and rev>=0 and rev==int(rev),
           days>train and days<=730 and days==int(days) and train==int(train) and 0<hours<=8 and ot>=0 and hours+ot<=10,
           mins>0 and rmin>0 and av['C45']>0 and av['C46']>=1,
           mix<=1 and skill<=1 and attr<1 and .05<=audit<=1 and 0<yield_<=1]
    for row,flag in enumerate(flags,52):assumptions[f'C{row}']='OK' if flag else 'Check input'
    status='Ready' if all(flags) else 'Input needed'
    assumptions['D7']=status;fc[6]=status
    if not all(flags):
        for row in [9,10,11,12,13,14,*range(38,51),*range(52,59)]:fc[row]='Input needed'
        return {'Assumptions':assumptions,'Forecast':{f'C{k}':v for k,v in fc.items()}}
    # Primary dimensions: available person-hours, labor required per submitted attempt, budget.
    capacity=(days-train)*(hours+ot)*(1-attr/2)
    expert=math.floor(contrib*skill)
    minutes=mins*((1-mix)+mix*av['C45'])
    specialist_limit=(expert*capacity*60/(mins*mix*av['C45'])) if mix else contrib*capacity*60/minutes
    training=fixed+train*hours*(contrib*wage+rev*rwage)
    blended=(hours+av['C46']*ot)/(hours+ot)
    marginal=((minutes*wage+(1+audit)*rmin*rwage)/60)*blended+bonus
    general_limit=contrib*capacity*60/minutes
    review_limit=rev*capacity*60/(rmin*(1+audit))
    funded=max(0,(budget-training)/marginal) if marginal else (min(general_limit,review_limit,specialist_limit) if budget>=training else 0)
    units=math.trunc(min(specialist_limit,general_limit,review_limit,funded))
    accepted=min(target,math.trunc(units*yield_))
    used=min(units,math.ceil(target/yield_))
    earnings=contract*accepted/target
    cost=training+used*marginal
    profit=earnings-cost
    margin=profit/earnings if earnings else 'n.a.'
    fc.update(dict(zip([38,39,40,41,42,43,44,45,46,47,48,49,50,52,53,54,55,56,57,58],
        [capacity,expert,minutes,general_limit,specialist_limit,review_limit,training,blended,marginal,funded,units,accepted,target-accepted,used,earnings,used*marginal,training,cost,profit,margin])))
    fc.update({j:fc[k] for j,k in [(9,49),(10,53),(11,56),(12,57),(13,58),(14,50)]})
    return {'Assumptions':assumptions,'Forecast':{f'C{k}':v for k,v in fc.items()}}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',type=Path,default=ROOT/'evidence/independent/finance/post/workbook.json')
    args=ap.parse_args()
    variants={c:(c,{}) for c in CASES}
    variants.update({
        'valid-zero-reviewers':('Baseline',{'C16':0}), 'valid-zero-specialists':('Baseline',{'C34':0}),
        'valid-zero-complexity':('Baseline',{'C33':0}), 'valid-tight-budget':('Baseline',{'C43':100}),
        'valid-full-yield':('Baseline',{'C38':1}), 'valid-perturbed-drivers':('Overtime',{'C39':30,'C41':.75,'C45':2.2,'C46':1.75,'C32':15}),
        'blank-selected-reviewers':('Baseline',{'C16':None}),'blank-inactive-reviewers':('Baseline',{'C17':None}),
        'invalid-negative-reviewers':('Baseline',{'C16':-10}), 'invalid-oversized-yield':('Baseline',{'C38':1.5}),
        'invalid-zero-yield':('Baseline',{'C38':0}), 'invalid-zero-target':('Baseline',{'C28':0}),
        'valid-zero-variable-cost':('Baseline',{'C39':0,'C40':0,'C41':0}),
        'invalid-no-training-days-left':('Baseline',{'C31':45}),
        'blank-required-contract':('Baseline',{'C44':None}),'invalid-selector':('Unknown case',{}),
    })
    # Perturb every editable numeric input once, selecting its owning case.
    for n,case in enumerate(CASES):
        for base,value in ((10,37),(16,19),(22,.75)):
            address=f'C{base+n}'
            variants['single-input-'+address]=(case,{address:value})
    drivers=[40000,144,5.5,2,30,.31,.35,.05,9,.11,.89,29,35,.70,29000,790000,1200000,1.9,1.8]
    for row,value in enumerate(drivers,28):
        address=f'C{row}';variants['single-input-'+address]=('Baseline',{address:value})
    original_hash=hashlib.sha256(BOOK.read_bytes()).hexdigest()
    formulas=openpyxl.load_workbook(BOOK,data_only=False)
    faddr={s.title:[c.coordinate for row in s for c in row if c.data_type=='f'] for s in formulas}
    rows=[]
    with TemporaryDirectory(prefix='atlas-workbook-reconcile-') as td:
        tmp=Path(td); results=tmp/'results';results.mkdir()
        candidates=[]
        for n,(label,(case,edits)) in enumerate(variants.items()):
            p=tmp/f'case-{n}.xlsx'
            fixture(p,case,edits);candidates.append(p)
        out=subprocess.run(['soffice','-env:UserInstallation='+ (tmp/'profile').as_uri(),'--headless','--convert-to','xlsx','--outdir',str(results),*map(str,candidates)],capture_output=True,text=True,timeout=300)
        if out.returncode:raise RuntimeError(out.stdout+out.stderr)
        for path,(label,(case,edits)) in zip(candidates,variants.items()):
            native=openpyxl.load_workbook(results/path.name,data_only=True)
            fm=openpyxl.load_workbook(path,data_only=False)
            observed={sheet:{cell:native[sheet][cell].value for cell in cells} for sheet,cells in faddr.items()}
            errors={sheet:{a:v for a,v in cells.items() if isinstance(v,str) and v.startswith(('#DIV/0!','#NUM!','#VALUE!','#N/A','#REF!','#NAME?'))} for sheet,cells in observed.items()}
            try:
                expected=oracle(fm['Assumptions'],case)
            except (ZeroDivisionError,ValueError):
                expected=None
            differences=[]
            if expected:
                for sheet,cells in expected.items():
                    assert set(cells)==set(faddr[sheet])
                    for cell,want in cells.items():
                        got=observed[sheet][cell]
                        if isinstance(want,(int,float)) and isinstance(got,(int,float)):
                            ok=math.isclose(got,want,rel_tol=1e-10,abs_tol=1e-7)
                        else:ok=got==want or (want is None and got=='')
                        if not ok:differences.append({'sheet':sheet,'cell':cell,'actual':got,'expected':want})
            rows.append(dict(variant=label,case=case,edits=edits,checks=sum(map(len,faddr.values())) if expected else 0,
                             differences=differences,errors=errors,observed=observed))
    assert hashlib.sha256(BOOK.read_bytes()).hexdigest()==original_hash
    receipt=dict(label='Synthetic data • Portfolio simulation',sha256=original_hash,engine=subprocess.check_output(['soffice','--version'],text=True).strip(),
                 source='reports/research/northstar-financial-model.xlsx',formulas=faddr,variants=rows)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({r['variant']:(r['checks'],len(r['differences']),r['observed']['Forecast']['C9'],r['errors']['Forecast']) for r in rows},indent=2))

if __name__=='__main__':main()
