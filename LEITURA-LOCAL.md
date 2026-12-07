# Leitura local de estudos

O botão de áudio prepara WAV no aparelho usando [meSpeak.js 1.9.7.1](https://www.masswerk.at/mespeak/) (GPL, voz eSpeak em português brasileiro, voz masculina brasileira padrão, em ritmo mais lento e com pausas entre palavras). Os arquivos privados e o texto extraído não são enviados a um serviço de voz. Os trechos são transferidos apenas ao Worker do próprio aplicativo. O reprodutor usa a saída de mídia selecionada no aparelho.

O pacote local é gerado com gzip a partir de três arquivos sem modificações da [distribuição original do mantenedor](https://www.masswerk.at/mespeak/mespeak_1-9-7-1.zip), cujo SHA-256 é `3101fbc48209491a8546ee097ea2aa75d2cfd0960d6dad4b279a45c32b5dc2b1`. O pacote publicado tem SHA-256 `000da4b09e4d8a16cdc7a17d162e59a73af8f355a3b33bf262429c507cf1e129`. O código e as referências de [speak.js](https://github.com/kripken/speak.js), [eSpeak](https://espeak.sourceforge.net/) e da GPL acompanham a distribuição original.


## Voz natural (opcional)
A voz natural usa o [Piper](https://github.com/Mintplex-Labs/piper-tts-web), versão 1.0.3, com a [voz Faber de português brasileiro](https://huggingface.co/rhasspy/piper-voices/tree/main/pt/pt_BR/faber/medium). O processamento acontece no Worker local. O primeiro uso só inicia por toque explícito e baixa os arquivos públicos do modelo e do motor; não envia o texto do estudo ao serviço. A voz leve continua disponível sem esse download maior.
