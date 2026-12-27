"""Speech-pattern candidate detector: lexical/temporal evidence, never mental state.
Use ASR word timestamps with confidence and report uncertainty."""
import re,unicodedata,math
def clean(x):
 return re.sub(r"[^\wÀ-ÿ'-]+","",unicodedata.normalize("NFC",str(x)).casefold(),flags=re.UNICODE)
LEX={
 'pt':{'filled':{'ã','hã','ahn','hum','hmm','ham','umm','uhm'},'ambiguous':{'é','ah','então','né','tipo','assim','bom'},'colloquial':{'mano','bora','véi','velho','cara','tá','tô','beleza','massa','daora','valeu','oxente','uai','bah'}},
 'en':{'filled':{'uh','um','erm','hmm','uhm','ah'},'ambiguous':{'like','well','so','oh'},'colloquial':{'gonna','wanna','kinda','dunno'}}
}
def detect(words,language,minimum_confidence=.45):
 if language not in LEX:raise ValueError('unsupported language')
 if not isinstance(words,list) or len(words)>10000 or not 0<=minimum_confidence<=1:raise ValueError('word data')
 if any(not isinstance(w,dict) for w in words):raise ValueError('word schema')
 events=[];prior=None;lex=LEX[language]
 for i,w in enumerate(words):
  token=clean(w.get('word',w.get('text','')));start=float(w['start']);end=float(w['end']);conf=w.get('confidence',w.get('probability'))
  if not math.isfinite(start) or not math.isfinite(end) or not 0<=start<=end or (prior and start<prior['start']):raise ValueError('time order')
  confidence=float(conf) if conf is not None else None
  valid=confidence is not None and 0<=confidence<=1 and confidence>=minimum_confidence
  before=start-prior['end'] if prior else start
  following=float(words[i+1]['start'])-end if i+1<len(words) else None
  def add(kind,reason,status='candidate'):
   events.append({'kind':kind,'token':token,'start':start,'end':end,'asr_confidence':confidence,'classification':status,'reason':reason})
  if before>=.35 and prior:events.append({'kind':'word_gap','token':'','start':prior['end'],'end':start,'asr_confidence':None,'classification':'candidate','reason':'gap between ASR words, not certified silence'})
  if valid and token in lex['filled']:add('filled_pause_candidate','lexical marker with ASR confidence')
  elif valid and token in lex['ambiguous']:
   if language=='pt' and token=='é' and (before>=.18 or (following is not None and following>=.18)) and end-start>=.2:add('filled_pause_ambiguous','elongated or separated é; may still be a verb')
   else:add('discourse_marker_candidate','context required, not automatically a hesitation')
  if valid and token in lex['colloquial']:add('colloquial_word_candidate','lexical evidence only, no regional accent claim')
  if valid and prior and prior['valid'] and token and token==prior['token']:add('repeat_candidate','adjacent repeated ASR word, may be intentional')
  if valid and token.endswith('-'):add('truncated_word_candidate','ASR transcription explicitly has trailing hyphen')
  prior={'start':start,'end':end,'token':token,'valid':valid}
 return {'language':language,'events':events,'scope':'candidate acoustic/lexical patterns from ASR; no inference about thoughts, speaker identity, accent or actual emotion','needs_audio_alignment':True,'laughter_detected':False,'breathing_detected':False}

