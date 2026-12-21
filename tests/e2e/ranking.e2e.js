const {JSDOM,VirtualConsole}=require('jsdom');const {execSync}=require('child_process');
const BASE=process.env.BASE||'http://127.0.0.1:8770',ROOT=require('path').resolve(__dirname,'../..');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let fails=0;const ok=(c,m)=>{console.log((c?'  OK   ':'  GAGAL ')+m);if(!c)fails++};
(async()=>{
  console.log(execSync('python3 scripts/seed_demo_activity.py',{cwd:ROOT}).toString().trim());
  const errs=[];const vc=new VirtualConsole();vc.on('jsdomError',e=>{const m=String(e.detail||e.message);if(!m.includes('fonts.googleapis'))errs.push(m)});
  const dom=await JSDOM.fromURL(BASE+'/',{runScripts:'dangerously',resources:'usable',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){
    w.fetch=(u,o)=>fetch(new URL(u,BASE).href,o);w.HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','')};w.HTMLDialogElement.prototype.close=function(){this.removeAttribute('open')};
    w.scrollTo=()=>{};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});w.confirm=()=>true;w.alert=m=>errs.push('alert: '+m);}});
  const w=dom.window,d=w.document,$=id=>d.getElementById(id),E=x=>w.eval(x);
  const click=el=>el.dispatchEvent(new w.MouseEvent('click',{bubbles:true}));
  const view=()=>[...d.querySelectorAll('.view.on')].map(x=>x.id).join(',');
  const wait=async(fn,ms=4000)=>{const t=Date.now();while(Date.now()-t<ms){if(fn())return true;await sleep(80)}return false};
  const rows=()=>$('tlist').querySelectorAll('tbody tr').length;
  await sleep(1500);

  console.log('1. Tamu (tanpa login) membuka Peringkat');
  ok([...d.querySelectorAll('.nl,.mi')].some(b=>b.dataset.go==='top'&&b.textContent==='Peringkat'),'menu "Peringkat" ada di menu hamburger');
  w.location.hash='#top';await wait(()=>rows()>0);
  ok(view()==='v-top','halaman Peringkat terbuka tanpa login');
  ok(rows()===15,'Paling dicari menampilkan 15 buku ('+rows()+')');
  ok($('tlist').textContent.includes('Dilihat')&&$('tlist').textContent.includes('Muncul'),'tiap baris menampilkan jumlah dilihat dan muncul');
  ok($('tqs').querySelectorAll('.chip').length>=5,'kata kunci paling dicari tampil sebagai chip ('+$('tqs').querySelectorAll('.chip').length+')');
  ok($('tbasis').textContent.includes('tanpa identitas'),'dasar penghitungan dinyatakan jelas');
  const nums=[...$('tlist').querySelectorAll('tbody tr')].map(r=>{const m=r.lastElementChild.textContent.match(/Dilihat (\d+) · Muncul (\d+)/);return +m[1]+ +m[2]});
  ok(nums.every((x,i)=>i===0||nums[i-1]>=x),'urut dari paling banyak: '+nums.slice(0,5).join(', ')+' ...');
  ok(!/demo\.user|demo-user|anon-/.test($('v-top').textContent),'tidak ada identitas pengguna di halaman');

  console.log('2. Tab Paling populer');
  click(d.querySelector('[data-ttab="populer"]'));await wait(()=>$('tlist').textContent.includes('penilaian')||$('tlist').textContent.includes('/5'));await sleep(300);
  ok(!$('tcat').hidden&&$('tdays').hidden,'filter kategori muncul, filter hari disembunyikan');
  ok(rows()===15&&$('tlist').querySelector('tbody tr').textContent.includes('Hunger Games'),'peringkat 1 populer: '+$('tlist').querySelector('tbody tr b').textContent);
  ok($('tbasis').textContent.includes('Goodreads'),'dasar penghitungan populer dinyatakan (Goodreads)');
  $('tcat').value='Jaringan Komputer';$('tcat').dispatchEvent(new w.Event('change'));await wait(()=>$('tlist').textContent.includes('belum punya data'));
  ok($('tlist').textContent.includes('belum punya data penilaian'),'kategori tanpa data rating dijelaskan, bukan kosong diam-diam');
  $('tcat').value='Fantasi & Fiksi Ilmiah';$('tcat').dispatchEvent(new w.Event('change'));await wait(()=>rows()>0);
  ok(rows()>0&&[...$('tlist').querySelectorAll('.meta')].filter(x=>x.textContent.includes('Fantasi')).length>0,'filter kategori Fantasi: '+rows()+' buku');

  console.log('3. Akun pengunjung melihat hal yang sama');
  click(d.querySelector('[data-go="login"]'));await sleep(200);
  $('lu').value='pengunjung';$('lp').value='pengunjung123';click($('lgo'));await wait(()=>E('ME')&&E('ME.role')==='user');await sleep(500);
  ok(E('ME.role')==='user','login sebagai pengunjung');
  ok($('nl-admin').hidden,'pengunjung TIDAK punya menu Dashboard admin');
  w.location.hash='#top';await sleep(300);E('TOPTAB="dicari"');w.location.hash='#beranda';await sleep(200);w.location.hash='#top';await wait(()=>rows()>0);
  await sleep(800);ok(view()==='v-top'&&rows()===15&&!$('tdays').hidden,'pengunjung membuka Peringkat Paling dicari: view='+view()+' baris='+rows()+' tab='+E('TOPTAB')+' tdaysHidden='+$('tdays').hidden);
  ok(!/Pengguna terdaftar|Riwayat pencarian terbaru/.test($('v-top').textContent),'tidak ada data admin (log pencarian/pengguna) di halaman');
  click($('tlist').querySelector('[data-book]'));await sleep(500);
  ok($('dlg').hasAttribute('open')&&$('dgc').textContent.length>50,'klik judul membuka detail buku (ada form pinjam untuk pengunjung: '+(!!$('lbtn')||$('dgc').textContent.includes('dipinjam'))+')');
  $('dlg').removeAttribute('open');

  console.log('4. Beranda: tautan ke peringkat');
  w.location.hash='#beranda';await sleep(1500);
  const links=[...d.querySelectorAll('#v-beranda [data-go="top"]')];
  ok(links.length===2,'beranda punya 2 tautan "Lihat peringkat" ('+links.length+')');
  click(links.find(l=>l.dataset.tab==='populer'));await wait(()=>view()==='v-top'&&rows()>0);await sleep(300);
  ok(view()==='v-top'&&$('tcat').hidden===false,'tautan "Sedang populer" membuka tab Paling populer');

  console.log('\nGalat runtime di halaman:',errs.length?errs:'tidak ada');
  execSync('python3 scripts/seed_demo_activity.py --clear',{cwd:ROOT});
  console.log(fails?`\n${fails} PEMERIKSAAN GAGAL`:'\nSEMUA PEMERIKSAAN PERINGKAT LOLOS');process.exit(fails||errs.length?1:0);
})().catch(e=>{console.error('E2E error',e);process.exit(2)});
