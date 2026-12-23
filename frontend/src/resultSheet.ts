import type {createUniver} from '@univerjs/presets';
import type {ICellData} from '@univerjs/core';
export type Api=ReturnType<typeof createUniver>['univerAPI'];
export type Scalar=string|number|boolean|null;
export type Workbook=NonNullable<ReturnType<Api['getActiveWorkbook']>>;
export function cell(v:Scalar):ICellData{
  if(v===null)return {v:null};
  if(typeof v==='boolean')return {v:v?1:0,t:3};
  if(typeof v==='number')return {v,t:2};
  return {v,t:4};
}
// Initialize a new worksheet with typed values in a single sheet creation command.
export function resultSheet(wb:Workbook,base:string,rows:Scalar[][],width:number,header:boolean){
  if(width<1||width>512||rows.length>20000||rows.some(r=>r.length!==width||r.some(v=>v!==null&&!['string','number','boolean'].includes(typeof v))))throw new Error('结果表格式无效');
  const names=new Set(wb.getSheets().map(s=>s.getSheetName().toLowerCase()));
  let name=base,n=2;
  while(names.has(name.toLowerCase()))name=base+' '+n++;
  const cellData:Record<number,Record<number,ICellData>>={};
  rows.forEach((row,i)=>{row.forEach((v,j)=>{if(v!==null){(cellData[i]??={})[j]=cell(v);}});});
  const sh=wb.create(name,Math.max(100,rows.length),Math.max(26,width),{sheet:{cellData}});
  if(header&&rows.length){sh.getRange(0,0,1,width).setBackgroundColor('#194c43').setFontColor('#ffffff').setFontWeight('bold');}
  if(header && rows.length){
    for(let j=0;j<width;j++){const max=Math.max(...rows.slice(0,250).map(r=>Array.from(String(r[j]??'')).reduce((n,c)=>n+(c.charCodeAt(0)>255?2:1),0)));sh.setColumnWidth(j,Math.min(340,Math.max(92,max*7+22)));if(rows.length>1&&['P 值','双侧 P 值'].includes(String(rows[0][j])))sh.getRange(1,j,rows.length-1,1).setNumberFormat('[<0.001]"<0.001";0.000');}
  }
  wb.setActiveSheet(sh);
  return sh;
}
