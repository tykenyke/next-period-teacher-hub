"use strict";
/* Browser-only export. Text and numeric expressions remain editable in both packages. */
const paperExport=(()=>{
 const enc=new TextEncoder(), xmlHdr='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
 const xml=t=>esc(String(t??"").replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g,""));
 const crcTable=Array.from({length:256},(_,n)=>{
  for(let i=0;i<8;i++)n=n&1?0xedb88320^(n>>>1):n>>>1;
  return n;
 });
 function crc32(bytes){let n=-1;for(const t of bytes)n=(n>>>8)^crcTable[(n^t)&255];return ~n>>>0}
 // Uncompressed ZIP avoids a codec dependency and keeps HWPX mimetype as the first stored entry.
 function zip(files,mime){
  const content=[],directory=[];
  let end=0,total=0;
  function fields(...values){
   const b=[];
   for(const v of values){
    const n=Array.isArray(v)?v[0]:v;
    b.push(n&255,(n>>>8)&255);
    if(Array.isArray(v))b.push((n>>>16)&255,n>>>24);
   }
   return Uint8Array.from(b);
  }
  const entries=Object.entries(files);
  if(entries.length>65535)throw Error("파일 수가 너무 많습니다. 문서를 나눠 주세요.");
  for(const [key,value] of entries){
   const path=enc.encode(key),data=typeof value==="string"?enc.encode(value):value;
   const size=data.length,meta=[20,2048,0,0,33,[crc32(data)],[size],[size],path.length,0];
   const record=fields([0x04034b50],...meta),dir=fields([0x02014b50],20,...meta,0,0,0,[0],[end]);
   content.push(record,path,data);directory.push(dir,path);
   end+=record.length+path.length+size;total+=dir.length+path.length;
   if(end+total>0xffffffff)throw Error("문서를 나눠 저장하세요.");
  }
  const trailer=fields([0x06054b50],0,0,entries.length,entries.length,[total],[end],0);
  return new Blob([...content,...directory,trailer],{type:mime});
 }
 async function graphic(q){
  const img=new Image(),photo=paperTools.validPhoto(q.photo);
  if(!photo&&!q.graphic)return;
  if(photo)img.src=q.photo;
  else {
   const svg=examView.graph(q.graphic);
   if(!svg)return;
   img.src="data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="480" font-size="12" '));
  }
  await img.decode();
  const c=document.createElement("canvas");
  const ratio=Math.min(1,1200/Math.max(img.naturalWidth,img.naturalHeight));
  c.width=Math.max(1,Math.round(img.naturalWidth*ratio));c.height=Math.max(1,Math.round(img.naturalHeight*ratio));
  const g=c.getContext("2d");g.fillStyle="white";g.fillRect(0,0,c.width,c.height);g.drawImage(img,0,0,c.width,c.height);
  const blob=await new Promise(ok=>c.toBlob(ok,"image/png"));
  if(!blob)throw Error("그림을 읽을 수 없습니다.");
  const scale=Math.min(30000/c.width,12500/c.height);
  return {png:new Uint8Array(await blob.arrayBuffer()),width:Math.round(c.width*scale),height:Math.round(c.height*scale),alt:q.alt||"문항 자료"};
 }
 async function content(r,teacher){
  const s=r.settings,h=s.layout,lines=[],assets=[];
  function line(text,attrs={}){
   for(const t of String(text??"").split("\n"))lines.push({t,...attrs});
  }
  for(const [i,qs] of r.sheets.entries()){
   line([h?.school,h?.name||"학습지",s.subject,s.grade+"학년",s.variant?s.variant+"형":"",teacher?"교사용 정답·해설":"학생용"].filter(Boolean).join(" · "),{title:true,next:i>0});
   line([s.unit,h?.date,h?.period==="표시 안 함"?"":h?.period,h?.minutes?h.minutes+"분":"",s.total?s.total+"점":"",i+1+"쪽"].filter(Boolean).join("   "));
   if(!teacher)line("반 ______    번호 ______    이름 ____________________");
   for(const q of qs){
    const stem=q.number+". "+(q.points?"["+q.points+"점] ":"");
    if(teacher){
     line(stem+(paperTools.key(q)||"미입력"),{bold:true});
     for(const t of [q.explanation,q.objective&&"출제 의도　"+q.objective,q.rubric&&"채점 기준　"+q.rubric])if(t)line(t);
    }else{
     line(stem+q.question,{bold:true});
     if(q.material)line(q.material);
     const image=await graphic(q);
     if(image){assets.push(image);line("",{image,index:assets.length})}
     q.statements?.forEach((v,j)=>line("ㄱㄴㄷㄹㅁ"[j]+". "+v));
     q.choices?.forEach((v,j)=>line("①②③④⑤"[j]+" "+v));
     if(!q.choices?.length)line("답　________________________________________________");
    }
    line("");
   }
  }
  return {lines,assets};
 }
 function math(text,run,fraction){
  const el=document.createElement("template");
  el.innerHTML=mathText(text);
  return Array.from(el.content.childNodes,n=>n.nodeType===3?run(n.textContent):fraction(n.children[0].textContent,n.children[1].textContent)).join("");
 }
 function docx({lines,assets}){
  const ns="http://schemas.openxmlformats.org/",office=ns+"officeDocument/2006/relationships";
  const relationships=items=>xmlHdr+`<Relationships xmlns="${ns}package/2006/relationships">${items.map(([id,type,target])=>`<Relationship Id="rId${id}" Type="${office}/${type}" Target="${target}"/>`).join("")}</Relationships>`;
  const files={
   "[Content_Types].xml":xmlHdr+`<Types xmlns="${ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>`,
   "_rels/.rels":relationships([[1,"officeDocument","word/document.xml"]]),
   "word/_rels/document.xml.rels":relationships(assets.map((a,i)=>[i+1,"image","media/figure"+(i+1)+".png"]))
  };
  const drawing=(img,id)=>{
   const extent=`cx="${img.width*127}" cy="${img.height*127}"`;
   return `<w:r><w:drawing><wp:inline><wp:extent ${extent}/><wp:docPr id="${id}" name="figure${id}" descr="${xml(img.alt)}"/><a:graphic><a:graphicData uri="${ns}drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="${id}" name="figure${id}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rId${id}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext ${extent}/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>`;
  };
  const mrun=t=>`<m:r><m:t>${xml(t)}</m:t></m:r>`;
  const fraction=(a,b)=>`<m:oMath><m:f><m:num>${mrun(a)}</m:num><m:den>${mrun(b)}</m:den></m:f></m:oMath>`;
  const body=lines.map(l=>{
   const run=t=>`<w:r><w:rPr><w:rFonts w:ascii="Calibri" w:eastAsia="맑은 고딕"/>${l.title||l.bold?"<w:b/>":""}<w:sz w:val="${l.title?32:22}"/></w:rPr><w:t xml:space="preserve">${xml(t)}</w:t></w:r>`;
   return `<w:p><w:pPr>${l.bold||l.title?"<w:keepNext/>":""}${l.next?"<w:pageBreakBefore/>":""}<w:spacing w:after="45"/>${l.title?'<w:jc w:val="center"/>':""}</w:pPr>${l.image?drawing(l.image,l.index):math(l.t,run,fraction)}</w:p>`;
  }).join("");
  files["word/document.xml"]=xmlHdr+`<w:document xmlns:w="${ns}wordprocessingml/2006/main" xmlns:m="${ns}officeDocument/2006/math" xmlns:wp="${ns}drawingml/2006/wordprocessingDrawing" xmlns:pic="${ns}drawingml/2006/picture" xmlns:a="${ns}drawingml/2006/main" xmlns:r="${office}"><w:body>${body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="900" w:bottom="900" w:left="1000" w:right="1000" w:header="350" w:footer="350" w:gutter="0"/></w:sectPr></w:body></w:document>`;
  assets.forEach((item,i)=>files["word/media/figure"+(i+1)+".png"]=item.png);
  return zip(files,"application/vnd.openxmlformats-officedocument.wordprocessingml.document");
 }

 /* The empty styles and page settings are adapted from python-hwpx. See paper-hwpx-LICENSE.txt. */
 async function hwpx({lines,assets}){
  const response=await fetch("/web/paper-hwpx.json");
  if(!response.ok)throw Error("한글 기본 서식을 가져오지 못했습니다.");
  const files=await response.json();
  let serial=1001;
  const size=(w,h)=>`<hp:sz width="${w}" widthRelTo="ABSOLUTE" height="${h}" heightRelTo="ABSOLUTE" protect="0"/><hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="COLUMN" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/><hp:outMargin left="0" right="0" top="0" bottom="0"/>`;
  const figureId=i=>"BIN"+String(i).padStart(4,"0");
  const picture=(img,index)=>{
   const id=serial++,w=img.width,h=img.height;
   const matrices=["trans","sca","rot"].map(k=>`<hc:${k}Matrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>`).join("");
   return `<hp:pic id="${id}" zOrder="0" numberingType="PICTURE" textWrap="SQUARE" textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" href="" groupLevel="0" instid="${id}" reverse="0"><hp:offset x="0" y="0"/><hp:orgSz width="${w}" height="${h}"/><hp:curSz width="${w}" height="${h}"/><hp:flip horizontal="0" vertical="0"/><hp:rotationInfo angle="0" centerX="${Math.round(w/2)}" centerY="${Math.round(h/2)}" rotateimage="1"/><hp:renderingInfo>${matrices}</hp:renderingInfo><hp:imgRect><hc:pt0 x="0" y="0"/><hc:pt1 x="${w}" y="0"/><hc:pt2 x="${w}" y="${h}"/><hc:pt3 x="0" y="${h}"/></hp:imgRect><hp:imgClip left="0" right="${w}" top="0" bottom="${h}"/><hp:inMargin left="0" right="0" top="0" bottom="0"/><hp:imgDim dimwidth="${w}" dimheight="${h}"/><hc:img binaryItemIDRef="${figureId(index)}" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/><hp:effects/>${size(w,h)}<hp:shapeComment>${xml(img.alt)}</hp:shapeComment></hp:pic>`;
  };
  const fraction=(a,b)=>`<hp:equation id="${serial++}" zOrder="0" numberingType="EQUATION" textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" version="Equation Version 60" baseLine="62" textColor="#000000" baseUnit="1000" lineMode="CHAR" font="HYhwpEQ">${size(Math.min(40000,900+640*Math.max(a.length,b.length)),2650)}<hp:script>{${xml(a)}} over {${xml(b)}}</hp:script></hp:equation>`;
  const contents=lines.map((l,i)=>{
   const body=l.image?picture(l.image,l.index):math(l.t,t=>`<hp:t>${xml(t)}</hp:t>`,fraction);
   return `<hp:p id="${i+1}" paraPrIDRef="0" styleIDRef="0" pageBreak="${+!!l.next}" columnBreak="0" merged="0"><hp:run charPrIDRef="0">${body||"<hp:t/>"}</hp:run></hp:p>`;
  }).join("");
  const refs=assets.map((a,i)=>{
   const k=figureId(i+1),file="BinData/"+k+".png";
   files[file]=a.png;
   return `<opf:item id="${k}" href="${file}" media-type="image/png" isEmbeded="1"/>`;
  }).join("");
  files["Contents/section0.xml"]=files["Contents/section0.xml"].replace("</hs:sec>",()=>contents+"</hs:sec>");
  files["Contents/content.hpf"]=files["Contents/content.hpf"].replace("</opf:manifest>",refs+"</opf:manifest>").replace("<opf:title/>",()=>`<opf:title>${xml(lines[0].t)}</opf:title>`);
  files["Preview/PrvText.txt"]=lines.map(l=>l.t).join("\r\n");
  return zip(files,"application/hwp+zip");
 }
 async function write(type,r,teacher,filename){
  const documentRows=await content(structuredClone(r),teacher);
  const blob=type==="DOCX"?docx(documentRows):await hwpx(documentRows);
  const url=URL.createObjectURL(blob);
  const a=document.createElement("a");a.href=url;a.download=filename+"."+type.toLowerCase();
  a.click();setTimeout(()=>URL.revokeObjectURL(url),15000);
 }
 return {write};
})();
