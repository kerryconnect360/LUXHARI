(function(){
  // Turn a failed remote photo into a calm visual surface rather than a broken-image icon.
  document.querySelectorAll('img').forEach(img=>{
    img.addEventListener('error',()=>{
      img.classList.add('image-failed');
      img.style.display='none';
      const parent=img.closest('.drawer-category-photo,.tile-media,.uniform-photo,.product-visual,.mini-card,.campaign-card-image,.orbit-image,.admin-product-photo');
      if(parent)parent.classList.add('image-missing');
    },{once:true});
  });

  const drawer=document.getElementById('drawer'),scrim=document.getElementById('scrim');
  function openDrawer(){drawer?.classList.add('open');scrim?.classList.add('open')}
  function closeDrawer(){drawer?.classList.remove('open');scrim?.classList.remove('open')}
  document.getElementById('mobileMenu')?.addEventListener('click',openDrawer);
  document.querySelector('.menu-toggle')?.addEventListener('click',openDrawer);
  document.getElementById('drawerClose')?.addEventListener('click',closeDrawer);
  scrim?.addEventListener('click',closeDrawer);
  document.querySelectorAll('.drawer-nav a').forEach(a=>a.addEventListener('click',closeDrawer));

  const dm=document.getElementById('dmModal'),calc=document.getElementById('calculatorModal');
  function openModal(el){if(!el)return;el.classList.add('open');el.setAttribute('aria-hidden','false');document.body.style.overflow='hidden';const first=el.querySelector('input,select,textarea');setTimeout(()=>first?.focus(),80)}
  function closeModals(){[dm,calc].forEach(el=>{el?.classList.remove('open');el?.setAttribute('aria-hidden','true')});document.body.style.overflow=''}
  document.querySelectorAll('[data-open-dm]').forEach(b=>b.addEventListener('click',()=>openModal(dm)));
  document.querySelectorAll('[data-open-calculator]').forEach(b=>b.addEventListener('click',()=>openModal(calc)));
  document.querySelectorAll('[data-close-modal]').forEach(b=>b.addEventListener('click',closeModals));
  document.querySelectorAll('.modal-close').forEach(b=>b.addEventListener('click',closeModals));
  document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeModals();closeDrawer()}});


  document.querySelectorAll('[data-product-whatsapp]').forEach(link=>link.addEventListener('click',e=>{
    const form=document.querySelector('.product-buy-form');
    if(!form)return;
    const variant=form.querySelector('[name="variant"]')?.value?.trim()||'Not specified';
    const quantity=form.querySelector('[name="quantity"]')?.value||'1';
    const name=document.querySelector('.product-info h1')?.textContent?.trim()||'a LUXHARI product';
    const price=document.querySelector('.product-info .price')?.textContent?.trim()||'';
    const message=`Hello LUXHARI, I would like to enquire/order ${name}. Price: ${price}. Size/colour: ${variant}. Quantity: ${quantity}. Please confirm availability.`;
    link.href='https://wa.me/254757817361?text='+encodeURIComponent(message);
  }));

  document.querySelectorAll('[data-love]').forEach(btn=>btn.addEventListener('click',async(e)=>{
    e.preventDefault();e.stopPropagation();const id=btn.dataset.love;let saved=JSON.parse(localStorage.getItem('luxhari_interests')||'[]');
    if(!saved.includes(id))saved.push(id);else saved=saved.filter(x=>x!==id);localStorage.setItem('luxhari_interests',JSON.stringify(saved));
    try{const r=await fetch('/api/love/'+id,{method:'POST'});const data=await r.json();const span=btn.querySelector('span');if(span)span.textContent=data.loves}catch(err){}
    btn.firstChild.textContent=saved.includes(id)?'♥ ':'♡ ';
  }));
  const grid=document.getElementById('interestGrid'),empty=document.getElementById('interestEmpty');
  if(grid){const ids=JSON.parse(localStorage.getItem('luxhari_interests')||'[]');Promise.all(ids.map(id=>fetch('/product/'+id).then(r=>r.ok?r.text():null).catch(()=>null))).then(htmls=>{const pages=htmls.filter(Boolean);if(!pages.length){empty.style.display='block';return}empty.style.display='none';pages.forEach(html=>{const doc=new DOMParser().parseFromString(html,'text/html');const card=doc.querySelector('.product-page');if(!card)return;const a=document.createElement('a');a.className='mini-card';a.href=card.querySelector('form')?.action?.replace('/cart/add/','/product/')||'#';const img=card.querySelector('.product-visual img');if(img){a.innerHTML='<img src="'+img.src+'" alt=""><h3>'+doc.querySelector('.product-info h1')?.textContent+'</h3><p>'+doc.querySelector('.price')?.textContent+'</p>';grid.appendChild(a)}})})}
  setTimeout(()=>document.querySelectorAll('.toast').forEach(t=>{t.style.opacity='0';t.style.transform='translateY(-8px)';setTimeout(()=>t.remove(),4500)}),3000);
})();
