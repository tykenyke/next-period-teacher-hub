"use strict";
// 교사가 입력한 평문에서 분수만 조판한다. 원문은 편집과 TXT 저장을 위해 그대로 보관한다.
const mathText=(()=>{
 const unicode={"½":"1/2","⅓":"1/3","⅔":"2/3","¼":"1/4","¾":"3/4","⅕":"1/5","⅖":"2/5","⅗":"3/5","⅘":"4/5","⅙":"1/6","⅚":"5/6","⅛":"1/8","⅜":"3/8","⅝":"5/8","⅞":"7/8"};
 const atom=String.raw`(?:\([^()\n]{1,35}\)|(?:√|\\sqrt)?(?:\d+(?:\.\d+)?[a-zA-Z]?|[□△○π𝑥]|[a-zA-Z](?:\^\d+)?))`;
 const pattern=new RegExp(String.raw`https?://[^\s]+|\d{4}[/.-]\d{1,2}[/.-]\d{1,2}|\d{1,2}/\d{1,2}(?=\s*\([월화수목금토일]\))|\\(?:d|t)?frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}|(?<![\w/])(${atom})[ \t]*[/⁄∕][ \t]*([+-]?${atom})(?![\w/])`,"gu");
 function fraction(a,b){
  return `<span class="math-frac" role="math" aria-label="${esc(b)}분의 ${esc(a)}"><span>${esc(a)}</span><span>${esc(b)}</span></span>`;
 }
 return value=>{
  const raw=String(value??"").replace(/[½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]/g,c=>" "+unicode[c])
   .replace(/\\(?:times|cdot)\b/g,"×").replace(/\\div\b/g,"÷").replace(/\\sqrt\{([^{}]+)\}/g,"√$1")
   .replace(/\\[()[\]]/g,"").replace(/\$([^$\n]*[\\/][^$\n]*)\$/g,"$1");
  let pos=0,html="";
  for(const m of raw.matchAll(pattern)){
   html+=esc(raw.slice(pos,m.index));
   const a=m[1]??m[3],b=m[2]??m[4];
   html+=a&&!/^(m\/s|g\/L|V\/A|N\/A|A\/B|O\/X)$/i.test(m[0])?fraction(a,b):esc(m[0]);
   pos=m.index+m[0].length;
  }
  return html+esc(raw.slice(pos));
 };
})();
