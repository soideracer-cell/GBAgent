(()=>{
 const btn=document.getElementById('sound');
 let ctx,after,when,rate,epoch=0;
 async function pump(token){
   if(token!==epoch)return;
   try{
     const data=await (await fetch('/audio?after='+after)).arrayBuffer();
     if(token!==epoch)return;
     after=Number(new DataView(data).getBigUint64(0,true));
     const pcm=new Int16Array(data,8);
     if(pcm.length){
       const len=pcm.length/2, buffer=ctx.createBuffer(2,len,rate);
       for(let c=0;c<2;c++){
         const out=buffer.getChannelData(c);
         for(let i=0;i<len;i++)out[i]=pcm[2*i+c]/32768;
       }
       const src=ctx.createBufferSource();
       src.buffer=buffer;
       src.connect(ctx.destination);
       when=Math.max(when,ctx.currentTime+.045);
       if(when-ctx.currentTime<.35){src.start(when);when+=buffer.duration}
     }
   }catch(err){console.warn('Audio',err)}
   if(token===epoch)setTimeout(()=>pump(token),45);
 }
 btn.addEventListener('click',async()=>{
   const token=++epoch;
   if(ctx){await ctx.close();ctx=null;btn.textContent='开启声音';return}
   try{
     ctx=new AudioContext();
     await ctx.resume();
     const s=await(await fetch(btn.dataset.status || '/status')).json();
     rate=s.rate;after=s.audio;when=0;
     btn.textContent='关闭声音';
     pump(token);
   }catch(err){btn.textContent='声音不可用';console.warn(err)}
 });
})();
