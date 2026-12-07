/* A leitura ocorre localmente; a rede é usada apenas para os arquivos públicos da voz. */
let session;
let progressId;
function getSession(){
 if(!session)session=(async()=>{
  if(!self.WebAssembly||!navigator.storage?.getDirectory)throw Error('Este navegador não oferece armazenamento para a voz natural.');
  const {TtsSession}=await import('https://cdn.jsdelivr.net/npm/@mintplex-labs/piper-tts-web@1.0.3/+esm');
  return TtsSession.create({
   voiceId:'pt_BR-faber-medium',
   progress:({loaded,total})=>{if(total&&progressId!==undefined)self.postMessage({id:progressId,progress:Math.min(100,Math.round(loaded/total*100))});}
  });
 })();
 return session;
}
self.onmessage=async event=>{
 const {id,text}=event.data||{};
 progressId=id;
 try{
  if(typeof text!=='string'||!text.trim()||text.length>650)throw Error('Trecho de leitura inválido.');
  const reader=await getSession();
  const blob=await reader.predict(text.normalize('NFC'));
  const wav=await blob.arrayBuffer();
  if(wav.byteLength<=44)throw Error('O modelo não gerou áudio.');
  self.postMessage({id,wav},[wav]);
 }catch(error){self.postMessage({id,error:error?.message||'Voz natural indisponível.'});}
};
