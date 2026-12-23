import type {Workbook} from './resultSheet';
export const MAX_DATA_CELLS=200000;
type Sh=ReturnType<Workbook['getActiveSheet']>;
const rect=/^\$?[A-Z]{1,3}\$?[1-9]\d{0,5}(:\$?[A-Z]{1,3}\$?[1-9]\d{0,5})?$/;
const rowRe=/^\$?([1-9]\d{0,5}):\$?([1-9]\d{0,5})$/;
const colRe=/^\$?([A-Z]{1,3}):\$?([A-Z]{1,3})$/;
function colIndex(s:string){let n=0;for(const c of s)n=n*26+c.charCodeAt(0)-64;return n-1;}
export function populatedBounds(sh:Sh){
  let r0=Infinity,r1=-1,c0=Infinity,c1=-1;
  sh.getSheet().getCellMatrix().forValue((r,c,v)=>{
    if(v&&(v.f||v.si||v.p||v.v!==undefined&&v.v!==null&&v.v!=='')){
      r0=Math.min(r0,r);r1=Math.max(r1,r);c0=Math.min(c0,c);c1=Math.max(c1,c);
    }
    return true;
  });
  if(r1<0)throw new Error('当前工作表没有数据');
  return {r0,r1,c0,c1};
}
export function wholeData(sh:Sh){
  const {r0,r1,c0,c1}=populatedBounds(sh);
  return sh.getRange(r0,c0,r1-r0+1,c1-c0+1);
}
export function resolveDataRange(sh:Sh,requested:string,autoEmpty=true){
  const s=requested.trim().toUpperCase();
  if(!s){if(autoEmpty)return wholeData(sh);throw new Error('请选择数据区域');}
  const rows=rowRe.exec(s),cols=colRe.exec(s);
  if(rows||cols){
    const b=populatedBounds(sh);
    if(rows){
      const lo=Number(rows[1])-1,hi=Number(rows[2])-1;
      if(lo>hi||hi>=sh.getMaxRows())throw new Error('整行选区越界');
      b.r0=Math.max(b.r0,lo);b.r1=Math.min(b.r1,hi);
    }else if(cols){
      const lo=colIndex(cols[1]),hi=colIndex(cols[2]);
      if(lo>hi||hi>=sh.getMaxColumns())throw new Error('整列选区越界');
      b.c0=Math.max(b.c0,lo);b.c1=Math.min(b.c1,hi);
    }
    if(b.r0>b.r1||b.c0>b.c1)throw new Error('所选行或列没有数据');
    return sh.getRange(b.r0,b.c0,b.r1-b.r0+1,b.c1-b.c0+1);
  }
  if(!rect.test(s))throw new Error('支持矩形 A1:D11、整行 1:3241、整列 A:D；或点击整表');
  return sh.getRange(s);
}
export function validateDataRange(sh:Sh,range:ReturnType<Sh['getRange']>){
  if(range.getRow()<0||range.getColumn()<0||range.getLastRow()>=sh.getMaxRows()||range.getLastColumn()>=sh.getMaxColumns()||range.getHeight()*range.getWidth()>MAX_DATA_CELLS)throw new Error('选区越界或超过 200,000 格；请缩小区域（最多 20,000 行、512 列）');
  if(range.isPartOfMerge())throw new Error('选区含合并单元格，请选择普通数据区域');
}
export function selectedData(wb:Workbook,whole=false){
  const sh=wb.getActiveSheet(),active=wb.getActiveRange();
  if(whole||!active)return wholeData(sh).getA1Notation();
  return resolveDataRange(sh,active.getA1Notation()).getA1Notation();
}
