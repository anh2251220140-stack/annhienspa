"""Exercise User appointment pagination with a forbidden DB and mocked requests."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

MOCK = r'''
window.uiErrors=[];
addEventListener('error',e=>uiErrors.push(e.message));
addEventListener('unhandledrejection',e=>uiErrors.push(String(e.reason)));
const fixtures=Array.from({length:11},(_,n)=>{
 const id=n+1,completed=id>=7;
 return {id,service:'Dịch vụ thử '+id,serviceId:id,employee:'Chuyên viên thử',
  date:'2026-12-23',time:'08:00',end:'09:00',status:completed?'completed':'pending',
  statusLabel:completed?'Đã hoàn thành':'Chờ xác nhận',invoiceId:completed?id+100:null,
  invoiceStatus:completed?'Đã thanh toán':null,cancellable:!completed,note:'Ghi chú thử '+id};
}).reverse();
const requests=[],posts=[];
let failList=false,slowPending=false;
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
window.fetch=async(path,options={})=>{
 requests.push(path);
 const respond=(body,status=200)=>({ok:status<400,json:async()=>JSON.parse(JSON.stringify(body))});
 if(path==='/api/reviews/')return respond({items:[{appointmentId:11}]});
 if(path.startsWith('/api/appointments/?')){
  const status=new URLSearchParams(path.split('?')[1]).get('status');
  const rows=fixtures.filter(x=>!status||x.status===status).map(x=>({...x}));
  await pause(status==='pending'&&slowPending?180:15);
  if(failList){failList=false;return respond({error:'Lỗi tải lịch hẹn thử nghiệm'},503);}
  return respond({items:rows});
 }
 const match=path.match(/^\/api\/appointments\/(\d+)\/status\/$/);
 if(match&&options.method==='POST'){
  posts.push({id:Number(match[1]),status:options.body.get('status'),csrf:options.headers['X-CSRFToken']});
  const item=fixtures.find(x=>x.id===Number(match[1]));
  item.status='cancelled';item.statusLabel='Đã hủy';item.cancellable=false;
  return respond({item});
 }
 throw Error('Unexpected endpoint: '+path);
};
'''

TESTS = r'''
(async()=>{
 const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
 let count=0;const check=(v,m)=>{if(!v)throw Error(m);count++;};
 const wait=ms=>new Promise(r=>setTimeout(r,ms||50));
 const cards=()=>all('#appointment-list .appointment-card');
 const codes=()=>cards().map(c=>c.querySelector('.eyebrow').textContent.trim());
 const filter=async value=>{$('[data-appointment-filter]').value=value;$('[data-appointment-filter]').dispatchEvent(new Event('change'));await wait();};
 try{
  await document.fonts.ready;await wait();
  check(cards().length===5,'first page has five appointments');
  check($('#appointment-page').textContent==='Trang 1 / 3 · 11 lịch hẹn','count and page total');
  check($('#appointment-prev').disabled&&!$('#appointment-next').disabled,'first page boundaries');
  const first=codes(),reads=requests.filter(p=>p.startsWith('/api/appointments/?')).length;
  const firstCard=cards()[0];
  check(firstCard.querySelector('a[href="invoice.html?id=111"]'),'invoice keeps actual FK');
  check(firstCard.querySelector('[data-review-appointment="11"]').textContent==='Chỉnh sửa đánh giá','existing review link label');
  check(cards()[1].querySelector('[data-review-appointment]').textContent==='Viết đánh giá','new review link label');
  const review=new URL(firstCard.querySelector('[data-review-appointment]').href);
  check(review.searchParams.get('id')==='11'&&review.searchParams.get('appointment')==='11'&&review.hash==='#reviews','review route and appointment preserved');
  firstCard.querySelector('summary').click();check(firstCard.querySelector('details').open&&firstCard.textContent.includes('Ghi chú thử 11'),'details still expand');
  $('#appointment-next').click();check(cards().length===5,'second page has five appointments');
  const second=codes();check(!second.some(c=>first.includes(c)),'no repeated appointment on page two');
  $('#appointment-next').click();const third=codes();
  check(cards().length===1&&$('#appointment-next').disabled,'last page remainder and disabled next');
  check(new Set([...first,...second,...third]).size===11,'all eleven appointments reachable exactly once');
  check(requests.filter(p=>p.startsWith('/api/appointments/?')).length===reads,'page navigation adds no API calls');
  $('#appointment-prev').click();check(cards().length===5,'previous page works');
  await filter('pending');
  check(cards().length===5&&$('#appointment-page').textContent==='Trang 1 / 2 · 6 lịch hẹn','filter resets page and total');
  $('#appointment-next').click();check(cards().length===1&&cards()[0].textContent.includes('LH-000001'),'filtered second page');
  $('[data-cancel="1"]').click();check(!!$('dialog[open]'),'cancellation dialog retained');
  $('[data-no]').click();await wait();check(posts.length===0,'keep appointment sends no POST');
  $('[data-cancel="1"]').click();$('[data-yes]').click();await wait();await wait();
  check(!$('dialog[open]'),'cancellation dialog closes after success');
  check(posts.length===1&&posts[0].id===1&&posts[0].status==='cancelled'&&posts[0].csrf==='test-token','cancel only selected appointment with unchanged payload');
  check(cards().length===5&&$('#appointment-page').textContent==='Trang 1 / 1 · 5 lịch hẹn','cancel clamps disappearing last page');
  check(!codes().some(c=>c.endsWith('LH-000001')),'cancelled item no longer shown under pending');
  await filter('cancelled');check(cards().length===1&&!$('[data-cancel]'),'cancelled state retained');
  await filter('confirmed');check(cards().length===0&&$('[data-appointment-pagination]').hidden&&$('#appointment-list').textContent.includes('chưa có lịch hẹn'),'empty list hides pager');
  failList=true;await filter('');check($('#appointment-list').textContent.includes('Lỗi tải lịch hẹn')&&$('[data-appointment-pagination]').hidden,'load failure hides stale pager');
  await filter('');check(cards().length===5,'recover from load failure');
  slowPending=true;await filter('pending');
  $('[data-appointment-filter]').value='completed';$('[data-appointment-filter]').dispatchEvent(new Event('change'));
  await wait(220);slowPending=false;
  check(cards().length===5&&cards().every(c=>c.textContent.includes('Đã hoàn thành')),'late filtered response cannot overwrite latest filter');
  check($('#appointment-page').textContent==='Trang 1 / 1 · 5 lịch hẹn','latest filter page count');
  await filter('');
  check(document.documentElement.scrollWidth<=innerWidth,'no horizontal overflow');
  check(uiErrors.length===0,'no browser errors: '+uiErrors.join(','));
  check(posts.length===1,'pagination and filtering do not mutate appointments');
  $('#appointment-next').click();
  document.body.insertAdjacentHTML('beforeend',`<pre id="test-result">PASS ${count}</pre>`);
 }catch(e){document.body.insertAdjacentHTML('beforeend','<pre id="test-result">FAIL '+e.message+'</pre>');}
})();
'''


def main():
    from tools.check_admin_promotions_ui import CHROME_CHECK
    chrome = CHROME_CHECK.replace(
        "for(let i=0;i<100&&!fs.existsSync(portFile);i++)await sleep(100);\n const [port,path]=fs.readFileSync(portFile,'utf8').trim().split(/\\r?\\n/);",
        "let portText='';for(let i=0;i<100;i++){try{portText=fs.readFileSync(portFile,'utf8').trim();if(portText.split(/\\r?\\n/).length>=2)break;}catch{}await sleep(100);}\n const [port,path]=portText.split(/\\r?\\n/);")
    chrome = chrome.replace("await call('Page.enable');", "await call('Network.enable');await call('Network.setBlockedURLs',{urls:['http://*','https://*']});await call('Page.enable');")
    from django.db.backends.base.base import BaseDatabaseWrapper
    with patch.object(BaseDatabaseWrapper, 'ensure_connection', side_effect=RuntimeError('Database forbidden in User appointments UI checks')):
        import django
        django.setup()
        from django.template.loader import render_to_string
        html = render_to_string('pages/appointments.html', {'auth_ui': {}, 'live_catalog': {}, 'live_promotions': {}})
        html = re.sub(r'<script\b[^>]*>.*?</script>', '', html, flags=re.S).replace('/static/', (ROOT/'static').as_uri()+'/')
        scripts = (ROOT/'static/js/ui.js').read_text(encoding='utf-8')+'\n;'+MOCK+'\n;'
        scripts += (ROOT/'static/js/live-booking.js').read_text(encoding='utf-8')+'\n;'+TESTS
        html = html.replace('</body>', '<input type="hidden" name="csrfmiddlewaretoken" value="test-token"><script>'+scripts+'</script></body>')
        with tempfile.TemporaryDirectory(prefix='user-appointments-ui-', dir=ROOT/'staticfiles') as temp:
            helper = Path(temp)/'chrome.cjs';helper.write_text(chrome, encoding='utf-8')
            fixture = Path(temp)/'appointments.html';fixture.write_text(html, encoding='utf-8')
            for width in (1440,768,500,390):
                config = dict(profile=str(Path(temp)/str(width)), width=width, url=fixture.as_uri(),
                    screenshot=str(ROOT/'staticfiles'/f'user-appointments-pages-{width}.png'), dom=str(ROOT/'staticfiles/user-appointments-ui-last.html'))
                result = subprocess.run([r'D:\node\node.exe',str(helper)], input=json.dumps(config), capture_output=True, encoding='utf-8', errors='replace', timeout=45)
                print(width,result.stdout.strip() or 'NO RESULT',flush=True)
                if result.returncode:
                    print(result.stderr[-1200:]);return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
