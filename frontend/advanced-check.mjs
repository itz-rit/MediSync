import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'msedge'})
const p=await browser.newPage()
p.setDefaultTimeout(45000)
p.on('pageerror',e=>{console.error(e);process.exitCode=1})
try{
 await p.goto('http://localhost:5173')
 await p.keyboard.press('Tab')
 assert.equal(await p.evaluate(()=>document.activeElement.name),'login')
 await p.keyboard.type('super')
 await p.keyboard.press('Tab')
 await p.keyboard.type('Meridian!26-super')
 await p.keyboard.press('Enter')
 await p.locator('main h1').waitFor()
 for(const page of ['analytics','intelligence','demand','waiting','risk','models','forecast','capacity','reports','assistant','automation','system']){
    await p.locator('nav a[href="#'+page+'"]').click()
    await p.locator('nav a[aria-current][href="#'+page+'"]').waitFor()
    await p.locator('main .loading').waitFor({state:'hidden'})
    if(page==='assistant'){await p.getByText('Visits today',{exact:true}).click();await p.getByText('Export summary').waitFor()}
    if(page==='models')await p.locator('main summary').first().click()
    if(page==='reports'){await p.getByText('Preview',{exact:true}).first().click();await p.locator('main tbody tr').first().waitFor()}
    if(page==='risk'){await p.getByText('Estimate no-show',{exact:true}).first().click();await p.locator('small[role=status]').filter({hasText:'Synthetic'}).first().waitFor()}
    assert.equal(await p.locator('[role=alert]').count(),0)
    console.log(page,'ok')
 }
 for(const width of [1440,820,390]){
    await p.setViewportSize({width,height:900})
    await p.evaluate(()=>location.hash='overview')
    await p.locator('main h1').waitFor()
    await p.waitForTimeout(550)
    const size=await p.evaluate(()=>document.documentElement.scrollWidth)
    console.log(width,size)
    if(size>width+1)process.exitCode=1
 }
 await p.getByText('Profile',{exact:true}).click()
 await p.getByText('Dark mode',{exact:true}).click()
 await p.locator('[data-theme=dark]').waitFor()
} catch(e){console.log((await p.locator('body').innerText()).slice(-400));throw e}finally{await browser.close()}
