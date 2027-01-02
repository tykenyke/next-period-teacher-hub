// node test_math_review.cjs — use the same review controls as the print toolbar.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const alert="자동 검산 범위 밖입니다. 조건과 풀이, 정답을 직접 확인하세요.";
const questions=Array.from({length:15},(_,i)=>({
 number:i+1, kind:"서술형", question:"도형 "+(i+1)+"의 넓이를 구하세요.",answer:"1/2",points:5,
 explanation:"면적을 계산합니다.",review:[alert],
}));
const result={settings:{},sheets:[questions],warnings:["교사 확인이 필요한 문항이 15개 있습니다. 배포하기 전에 정답과 자료를 검토하세요."]};
const script=fs.readFileSync(path.join(__dirname,"web/paper-tools.js"),"utf-8");
const tools=vm.runInNewContext(script+"\npaperTools",{result,page:"exam",esc:String});
const html=tools.controls(false,1);
assert.equal(html.split(alert).length-1,1);
assert.equal((html.match(/data-act="edit-\d+"/g)||[]).length,15);
assert.ok(html.includes("자동 검산 미지원"));
const q=questions[0];
q.question="1/2 × 3/4를 계산해 보세요. 풀이 과정을 함께 쓰세요.";
q.answer="3/8";
assert.equal(tools.review(q).length,0);
q.answer="1";
assert.ok(tools.controls(false,1).includes("정답 불일치 1문항"));
q.question="1/2 × 3/4의 값의 2배를 구하세요.";
assert.ok(tools.review(q).includes(alert));
q.question="1/2 × 3/4의 값을 구하세요.";
q.choices=["1/2","3/8","3/4","1"];
q.answer="2";
assert.equal(tools.review(q).length,0);
q.answer="1";
assert.ok(tools.review(q).includes("계산 결과와 정답 불일치"));
console.log("Grouped unresolved items retain all 15 edit buttons, mismatch and exact-choice checks passed");
