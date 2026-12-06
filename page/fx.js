(function(){
  var els=document.querySelectorAll('.tw,.evc,.st,.kpi');
  if(!('IntersectionObserver' in window)){return;}
  var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}});},{threshold:.12});
  els.forEach(function(el){el.classList.add('rv');io.observe(el);});
  document.querySelectorAll('.kpi b[data-n]').forEach(function(b){
    var n=+b.dataset.n,t0=null;b.textContent='0';
    function step(t){t0=t0||t;var k=Math.min(1,(t-t0)/900);b.textContent=Math.round(n*k);if(k<1)requestAnimationFrame(step);}
    requestAnimationFrame(step);
  });
})();
