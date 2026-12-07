/* Local-only meSpeak synthesis: document text never leaves this Worker. */
'use strict';
self.window=self;
self.document={createElement:()=>({})};
let loading;
function ready(){
 if(!loading)loading=(async()=>{
  if(typeof DecompressionStream!=='function')throw new Error('Este iPhone precisa usar a opção Leitura pelo iPhone.');
  const response=await fetch(new URL('leitura-voz-1.9.7.1.bin',self.location.href),{credentials:'same-origin'});
  if(!response.ok||!response.body)throw new Error('Não foi possível baixar a voz do aplicativo.');
  const bundle=await new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json();
  const resources=['engine','config','voice'].map(key=>URL.createObjectURL(new Blob([bundle[key]],{type:key==='engine'?'text/javascript':'application/json'})));
  try{
   self.importScripts(resources[0]);
   meSpeak.loadConfig(resources[1]);
   await new Promise((resolve,reject)=>{meSpeak.loadVoice(resources[2],ok=>ok?resolve():reject(new Error('Voz em português indisponível.')));});
   const deadline=Date.now()+10000;
   while(!meSpeak.isConfigLoaded()){
    if(Date.now()>deadline)throw new Error('Não foi possível ler a voz local.');
    await new Promise(resolve=>setTimeout(resolve,40));
   }
  }finally{for(const url of resources)URL.revokeObjectURL(url);}
 })();
 return loading;
}
self.onmessage=async event=>{
 const {id,text}=event.data||{};
 try{
  if(typeof text!=='string'||!text.trim()||text.length>650)throw new Error('Trecho de leitura inválido.');
  await ready();
  if(!meSpeak.isVoiceLoaded('pt'))throw new Error('A voz em português do Brasil não foi carregada.');
  const wav=meSpeak.speak(text.normalize('NFC'),{voice:'pt',variant:'f2',rawdata:true,speed:140,wordgap:2,amplitude:115});
  if(!(wav instanceof ArrayBuffer)||wav.byteLength<=44)throw new Error('Não foi possível gerar este trecho.');
  self.postMessage({id,wav},[wav]);
 }catch(error){self.postMessage({id,error:error.message});}
};
