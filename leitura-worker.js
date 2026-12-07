/* meSpeak is used only to synthesize local WAV chunks; media playback stays in the page. */
'use strict';
self.window=self;
self.document={createElement:()=>({})};
self.importScripts('./vendor/leitura/mespeak.js');
meSpeak.loadConfig('./vendor/leitura/mespeak_config.json');
const voiceReady=new Promise((resolve,reject)=>{
 meSpeak.loadVoice('./vendor/leitura/pt.json',(ok)=>{if(!ok)reject(new Error('Voz em português indisponível.'));else resolve();});
});
voiceReady.catch(()=>{});
async function ready(){
 await voiceReady;
 const deadline=Date.now()+10000;
 while(!meSpeak.isConfigLoaded()){
  if(Date.now()>deadline)throw new Error('Não foi possível carregar a voz local.');
  await new Promise(resolve=>setTimeout(resolve,50));
 }
}
self.onmessage=async event=>{
 const {id,text}=event.data||{};
 try{
  if(typeof text!=='string'||!text.trim()||text.length>650)throw new Error('Trecho de leitura inválido.');
  await ready();
  const wav=meSpeak.speak(text,{voice:'pt',variant:'f3',rawdata:true,speed:155,amplitude:115});
  if(!(wav instanceof ArrayBuffer)||wav.byteLength<=44)throw new Error('Não foi possível gerar este trecho.');
  self.postMessage({id,wav},[wav]);
 }catch(error){self.postMessage({id,error:error.message});}
};
