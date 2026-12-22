// Run with the optional artifact-tool development runtime; normal use needs only a spreadsheet reader.
import fs from "node:fs/promises";
import path from "node:path";
import {Workbook,SpreadsheetFile,FileBlob} from "@oai/artifact-tool";

const output=path.resolve(process.argv[2] || "reports/research");
const preview=path.resolve(process.argv[3] || "data/workbook-previews");
await Promise.all([fs.mkdir(output,{recursive:true}),fs.mkdir(preview,{recursive:true})]);
const wb=Workbook.create({defaultFont:"Helvetica Neue"});
const f=wb.worksheets.add("Forecast");
const a=wb.worksheets.add("Assumptions");
const dollar='"$"#,##0;("$"#,##0);"-"';
const percent='0.0%;(0.0%);0.0%';
const integer='#,##0;(#,##0);"-"';
const cases=["Baseline","Overtime","Twelve more reviewers","Ten-day extension"];
const cell=(s,addr,val)=>{s.getRange(addr).values=[[val]]};
const fx=(s,addr,formula)=>{s.getRange(addr).formulas=[[formula]]};
function setup(s,title,end){
  s.showGridLines=false;
  s.getRange("A1:E100").format.font={name:"Helvetica Neue",size:10,color:"#162C3A"};
  s.getRange("A1:A100").format.columnWidth=2.83203125;
  s.getRange("B1:B100").format.columnWidth=41;
  s.getRange("C1:C100").format.columnWidth=28;
  s.getRange("D1:D100").format.columnWidth=26;
  s.getRange("E1:E100").format.columnWidth=22;
  s.getRange("B5:E95").format.rowHeight=14;
  s.getRange("C6:C95").format.horizontalAlignment="right";
  s.getRange("C6:C95").format.numberFormat=integer;
  cell(s,"B2",title); cell(s,"B3",s.name);
  s.getRange("B2").format.font={name:"Helvetica Neue",size:14,bold:true,color:"#102F45"};
  s.getRange("B2:"+end+"2").format.borders={bottom:{style:"thin",color:"#95AAB3"}};
  cell(s,"B5","Case Selected:");
  s.getRange("C5").format.horizontalAlignment="center";
  s.getRange("C5").format.borders={preset:"outside",style:"dashed",color:"#638289"};
  cell(s,"B7","Synthetic data • Portfolio simulation");
  s.getRange("B7").format.font.italic=true;
}
function section(s,row,title,last="C"){
  cell(s,"A"+row,"x");s.getRange("A"+row).format.font.color="#A3B2B7";
  cell(s,"B"+row,title); const range=s.getRange("B"+row+":"+last+row);
  range.format.fill="#DBE9E8";range.format.font.bold=true;
}
function input(s,addr,v){
  cell(s,addr,v);s.getRange(addr).format.fill="#FFF4D7";s.getRange(addr).format.font.color="#0044A8";
}
setup(f,"Northstar staffing and profitability","C");
setup(a,"Northstar planning assumptions","E");
input(f,"C5",cases[0]);
f.getRange("C5").dataValidation={rule:{type:"list",values:cases}};
fx(a,"C5","=Forecast!C5");
a.getRange("C5").format.font.color="#007A51";
fx(a,"D5",'=IFERROR(MATCH(C5,E9:E12,0),0)');
cases.forEach((v,i)=>cell(a,"E"+(9+i),v));
cell(a,"E8","Scenario choices");
section(a,8,"Editable scenario assumptions");
const groups=[
  {row:9,label:"Working days",v:[40,40,40,50]},
  {row:15,label:"Reviewers",v:[27,27,39,27]},
  {row:21,label:"Daily overtime hours",v:[0,1.5,0,0]}
];
for(const g of groups){
  cell(a,"B"+g.row,g.label+" selected");
  fx(a,"C"+g.row,"=IF($D$5=0,0,CHOOSE($D$5,"+[1,2,3,4].map(n=>"C"+(g.row+n)).join(",")+"))");
  fx(a,"D"+g.row,'=IF(AND($D$5>0,COUNT(OFFSET(C'+(g.row+1)+',MAX(1,$D$5)-1,0))=1),"","Missing selected input")');
  a.getRange("C"+g.row).format.font.bold=true;
  g.v.forEach((v,i)=>{cell(a,"B"+(g.row+i+1),cases[i]);input(a,"C"+(g.row+i+1),v)});
}
section(a,27,"Shared operating assumptions");
const drivers=[
 ["Target accepted tasks",50000],["Contributors",148],["Regular daily hours",6],["Training workdays",1],
 ["Simple attempt minutes",24],["Complex share of attempts",.22],["Specialist share of contributors",.29],
 ["Attrition over the engagement",.04],["Minutes per review",8],["Independent audit coverage",.10],
 ["Expected yield per attempt",.85],["Contributor hourly rate ($)",26],["Reviewer hourly rate ($)",34],
 ["Per-attempt bonus ($)",.35],["Fixed overhead ($)",34000],["Cost budget ($)",1450000],
 ["Contract value ($)",1500000],["Complexity effort multiplier",1.8],["Overtime pay multiplier",1.5]
];
drivers.forEach(([label,v],i)=>{cell(a,"B"+(28+i),label);input(a,"C"+(28+i),v)});
for(const r of [33,34,35,37,38]) a.getRange("C"+r).setNumberFormat(percent);
for(const r of [42,43,44]) a.getRange("C"+r).setNumberFormat(dollar);
for(const r of [21,22,23,24,25,39,40,41,45,46]) a.getRange("C"+r).setNumberFormat('0.00');
cell(a,"B48","Source: Northstar project planning contract and workload assumptions.");
cell(a,"B49","Reference plans assume a five-day week and uniform attrition.");
cell(a,"B51","Input checks");
const rules=[
 ["Scenario selection",'D5>0'],
 ["Selected inputs present",'AND(D9="",D15="",D21="")'],
 ["Shared numeric inputs",'AND(COUNT(C28:C46)=19,MIN(C28:C46)>=0)'],
 ["Volume and staffing",'AND(C28>0,INT(C28)=C28,INT(C29)=C29,C15>=0,INT(C15)=C15)'],
 ["Usable days and hours",'AND(C9>C31,C9<=730,INT(C9)=C9,INT(C31)=C31,C30>0,C30<=8,C21>=0,C21+C30<=10)'],
 ["Handling, review and pay",'AND(C32>0,C36>0,C45>0,C46>=1)'],
 ["Mix, audit and yield",'AND(C33<=1,C34<=1,C35<1,C37>=0.05,C37<=1,C38>0,C38<=1)']
];
rules.forEach(([label,rule],i)=>{cell(a,"B"+(52+i),label);fx(a,"C"+(52+i),'=IFERROR(IF('+rule+',"OK","Check input"),"Check input")')});
fx(a,"D7",'=IF(COUNTIF(C52:C58,"OK")=7,"Ready","Input needed")');
cell(f,"B6","Model status");
fx(f,"C6","=Assumptions!D7");
section(f,8,"Deadline forecast");
const outputs={9:["Expected accepted tasks",49],10:["Earned revenue ($)",53],11:["Forecast cost ($)",56],12:["Forecast profit ($)",57],
13:["Forecast margin",58],14:["Backlog at deadline",50]};
for(const [r,[label,target]] of Object.entries(outputs)){cell(f,"B"+r,label);fx(f,"C"+r,"=C"+target)}
section(f,16,"Operating assumptions");
const links=[28,9,29,15,30,21,31,32,33,34,35,36,37,38,39,40,41,42,43,44];
links.forEach((r,i)=>{
  let label=a.getRange("B"+r).values[0][0].replace(" selected","");
  cell(f,"B"+(17+i),label);fx(f,"C"+(17+i),"=Assumptions!C"+r);f.getRange("C"+(17+i)).format.font.color="#007A51";
});
section(f,37,"Capacity and expected delivery");
const calculations={
 38:["Productive hours per worker","=(C18-C23)*(C21+C22)*(1-C27/2)"],
 39:["Available specialists","=ROUNDDOWN(C19*C26,0)"],
 40:["Weighted minutes per attempt","=C24*(1+(Assumptions!C45-1)*C25)"],
 41:["Contributor attempt capacity","=C19*C38*60/C40"],
 42:["Specialist attempt capacity","=IF(C25=0,C41,C39*C38*60/(C24*Assumptions!C45*C25))"],
 43:["Reviewer and audit attempt capacity","=C20*C38*60/(C28*(1+C29))"],
 44:["Training and fixed overhead ($)","=C34+C23*C21*(C19*C31+C20*C32)"],
 45:["Blended hourly pay multiplier","=(C21+Assumptions!C46*C22)/(C21+C22)"],
 46:["Variable cost per attempted task ($)","=C40/60*C31*C45+C28*(1+C29)/60*C32*C45+C33"],
 47:["Funded attempt capacity","=IF(C46=0,IF(C35>=C44,MIN(C41:C43),0),MAX(0,(C35-C44)/C46))"],
 48:["Deliverable attempt capacity","=ROUNDDOWN(MIN(C41:C43,C47),0)"],
 49:["Expected accepted tasks","=MIN(C17,ROUNDDOWN(C48*C30,0))"],
 50:["Outstanding tasks","=C17-C49"],
 52:["Attempts used for the target","=MIN(C48,ROUNDUP(C17/C30,0))"],
 53:["Earned revenue ($)","=C36*C49/C17"],
 54:["Variable operating cost ($)","=C52*C46"],
 55:["Training and overhead ($)","=C44"],
 56:["Forecast cost ($)","=SUM(C54:C55)"],
 57:["Forecast profit ($)","=C53-C56"],
 58:["Forecast margin",'=IFERROR(C57/C53,"n.a.")']
};
section(f,51,"Forecast economics");
for(const [r,[label,formula]] of Object.entries(calculations)){cell(f,"B"+r,label);fx(f,"C"+r,'=IF($C$6="Ready",'+formula.slice(1)+',"Input needed")')}
for(const r of [10,11,12,31,32,34,35,36,44,53,54,55,56,57]) f.getRange("C"+r).setNumberFormat(dollar);
for(const r of [13,25,26,27,29,30,58]) f.getRange("C"+r).setNumberFormat(percent);
for(const r of [21,22,33,38,40,45,46]) f.getRange("C"+r).setNumberFormat('0.00');
cell(f,"B60","Expected volume assumes average attendance and yield.");
cell(f,"B61","Use Atlas simulations for probability, lateness penalties and completion dates.");
wb.worksheets.setActiveWorksheet("Forecast");
wb.recalculate();
const xlsx=await SpreadsheetFile.exportXlsx(wb);
const dest=path.join(output,"northstar-financial-model.xlsx");await xlsx.save(dest);
const copy=await SpreadsheetFile.importXlsx(await FileBlob.load(dest));
const cf=copy.worksheets.getItem("Forecast"), ca=copy.worksheets.getItem("Assumptions");
const expected=new Map();
for(const n of cases){
  cell(cf,"C5",n);copy.recalculate();const v=cf.getRange("C9").values[0][0];
  if(!Number.isFinite(v)||v<1)throw Error("Invalid volume for "+n);
  expected.set(n,v);
}
if(expected.get("Twelve more reviewers")<=expected.get("Baseline"))throw Error("Reviewer constraint failed");
cell(cf,"C5","Baseline");cell(ca,"C17",null);copy.recalculate();
if(cf.getRange("C9").values[0][0]!==expected.get("Baseline"))throw Error("Unselected case changed results");
cell(ca,"C16",null);copy.recalculate();if(ca.getRange("D15").values[0][0]!=="Missing selected input")throw Error("Missing reviewers unflagged");
cell(ca,"C16",0);copy.recalculate();if(cf.getRange("C9").values[0][0]!==0)throw Error("Zero reviewers produced volume");
cell(ca,"C16",27);copy.recalculate();
if(cf.getRange("C9").values[0][0]!==expected.get("Baseline"))throw Error("Restored scenario mismatch");
for(const [s,range] of [[f,"A1:C36"],[f,"A37:C61"],[a,"A1:E49"],[a,"A50:C58"]]){
 const blob=await wb.render({sheetName:s.name,range,scale:1.2,format:"png"});
 await fs.writeFile(path.join(preview,s.name+range.replace(":","-")+".png"),new Uint8Array(await blob.arrayBuffer()));
}
console.log(JSON.stringify({scenarios:Object.fromEntries(expected),output:dest,checks:["case recalculation","unselected blank","selected blank","zero reviewers","restored baseline"]}));
