import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
try{
 const page=await browser.newPage()
 page.setDefaultTimeout(45000)
 await page.goto('http://localhost:5173')
 assert.equal(await page.locator('form input:required').count(),2)
 assert.equal(await page.locator('form input').evaluateAll(nodes=>nodes.every(n=>n.labels.length>0)),true)
 const contrast=await page.evaluate(()=>{
 const lum=css=>css.match(/\d+/g).slice(0,3).map(v=>+v/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0)
 const style=getComputedStyle(document.querySelector('form .primary'))
 return (lum(style.color)+.05)/(lum(style.backgroundColor)+.05)
 })
 console.log('Sign-in contrast',contrast)
 assert.ok(contrast>=4.5)
 let resume
 const gate=new Promise(resolve=>{resume=resolve})

 await page.fill('[name=login]','admin')
 await page.fill('[name=password]','Meridian!26-admin')
 await page.locator('form button').click()
 await page.locator('main h1').waitFor()
 await page.route('**/api/v1/workspace',async r=>{await gate;await r.fulfill({status:503,json:{detail:'Temporarily unavailable'}})})
 await page.reload()
 await page.locator('.loading').waitFor()
 resume()
 await page.getByText('Temporarily unavailable',{exact:false}).first().waitFor()
 await page.unroute('**/api/v1/workspace')
 await page.getByText('Retry',{exact:true}).click()
 await page.locator('main h1').waitFor()
 await page.getByText('Sign out',{exact:true}).click()
 console.log('Labels, loading, simulated failure and retry passed')
}finally{await browser.close()}
