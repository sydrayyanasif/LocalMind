const assert=require("node:assert/strict");
const {chromium}=require("playwright");
(async()=>{
 const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL});
 try{
 const page=await browser.newPage();
 await page.addScriptTag({path:"engine.js"});
 const result=await page.evaluate(async()=>{
   const upload=text=>api("upload",{},new File([text],"notes.txt"));
   const ask=(q,history=[])=>respond(q,"ask",["notes.txt"],history);
   await upload("Orchid pricing is two.");
   const first=ask("Orchid pricing");
   const fresh=ask("more details",[first]);
   await api("remove",{name:"notes.txt"});
   await upload("Orchid scheduling is closed.\n\nBird details changed.");
   const replaced=ask("more details",[first]);
   return [fresh.hits.length,replaced.hits.length,replaced.versions[0]!==first.versions[0],replaced.hits[0][1]];
 });
 assert.deepEqual(result,[1,1,true,"Bird details changed."]);
 console.log("Same-name replacement context test passed");
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
