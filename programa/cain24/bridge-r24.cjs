"use strict";
const R=require("./R24/engine/planner");
let s="";
process.stdin.setEncoding("utf8");process.stdin.on("data",x=>{s+=x;if(s.length>262144)process.exit(2)});process.stdin.on("end",()=>{
 try{const x=JSON.parse(s);if(x.action!=="request")throw Error("request only");const o=R.create(x.memory||{}).request(x.request);console.log(JSON.stringify({ok:true,result:o}))}
 catch(e){console.log(JSON.stringify({ok:false,error:String(e.message).slice(0,160)}));process.exitCode=1}
})
