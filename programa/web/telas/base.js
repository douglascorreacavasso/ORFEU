/* Peças comuns das telas novas: barra superior, tocador, ícones, ondas, menus e janelas. */
(()=>{'use strict';
const h=(tag,props,...filhos)=>{
  const [nome,...classes]=tag.split('.');const e=document.createElement(nome||'div');if(classes.length)e.className=classes.join(' ');
  for(const [k,v] of Object.entries(props||{})){
    if(v===undefined||v===null||v===false)continue;
    if(k.startsWith('on'))e.addEventListener(k.slice(2),v);
    else if(k==='style')e.style.cssText=v;
    else if(k==='class')e.className+=' '+v;
    else if(k in e&&!['list','form'].includes(k)&&!k.includes('-'))e[k]=v;
    else e.setAttribute(k,v===true?'':v);
  }
  if(nome==='button'&&!e.hasAttribute('type'))e.type='button';
  for(const f of filhos.flat(3))if(f!==null&&f!==undefined&&f!==false)e.append(f);
  return e;
};
const D={
 biblio:'<path d="M3 4h5v16H3zM8 4h5v16H8zM13 5.500l4.500-1.300L22 19l-4.500 1.300zM3 8h5M8 8h5"/>',
 misturar:'<path d="M2 7h4c6 0 6 10 12 10h3M2 17h4c2.200 0 3.600-1.400 4.700-3M13.500 9.500C14.600 8 16 7 18 7h3M18.500 4 21.500 7l-3 3M18.500 14l3 3-3 3"/>',
 cadeado:'<rect x="5" y="10.500" width="14" height="10.500" rx="1.500"/><path d="M8 10.500V7a4 4 0 0 1 8 0v3.500M12 14.500v2.500"/>',
 elo:'<path d="M10 14a4 4 0 0 0 5.700 0l3.600-3.600a4 4 0 0 0-5.700-5.700L12 6.300M14 10a4 4 0 0 0-5.700 0l-3.600 3.600a4 4 0 0 0 5.700 5.700L12 17.700"/>',
 vira:'<path d="M9 5v14L3 12zM15 5v14l6-7z"/>',
 ambos:'<path d="M2.500 12h19M7 7l-4.500 5L7 17M17 7l4.500 5-4.500 5"/>',
 vaivem:'<path d="M3 8h17M16 4l4.500 4L16 12M21 16H4M8 12l-4.500 4L8 20"/>',
 graves:'<path d="M2 12h3l2-5 3 11 3-14 3 12 2-6 1.500 2H22"/>',
 medios:'<path d="M6 3v18M12 3v18M18 3v18"/><path d="M3.500 14h5M9.500 8h5M15.500 15h5" stroke-width="3"/>',
 agudos:'<path d="M4 21v-5M9.300 21v-9M14.600 21V8M20 21V3" stroke-width="2.600"/>',
 sino:'<path d="M2 18c6 0 5-12 10-12s4 12 10 12"/>',
 estrela:'<path d="M12 2.500 14.300 9.700 21.500 12 14.300 14.300 12 21.500 9.700 14.300 2.500 12 9.700 9.700z"/>',
 falar:'<circle cx="6" cy="15" r="3.500"/><path d="M9.500 11.500V19M13 18.500c2.300 0 2.500-1.800 2.500-3.500V8M15.500 8a3 3 0 1 1 3 3v8.500"/>',
 onda1:'<path d="M2 18c2.500 0 3-6 5-6s1.500 4 3.500 4S13.500 6 16 6s2 8 6 8"/>',
 lapisL:'<path d="m4 20 1-5L16.500 3.500l4 4L9 19zM13.500 6.500l4 4"/>',
 juntas:'<circle cx="8.500" cy="12" r="6.500"/><circle cx="15.500" cy="12" r="6.500"/>',
 cima:'<path d="m5 15 7-7 7 7"/>',
 certoC:'<circle cx="12" cy="12" r="10"/><path d="m7.500 12.500 3 3 6-7"/>',
 cortar:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.500 7.700 20 18M8.500 16.300 20 6"/>',
 dividir:'<path d="M12 3v18M8 6H4v12h4M16 6h4v12h-4"/>',
 direita:'<path d="m9 5 7 7-7 7"/>',
 ligar:'<path d="M12 3v9M6.500 6.500a8 8 0 1 0 11 0"/>',
 atualizar:'<path d="M20 11a8 8 0 1 0-2.300 6.300M20 4v7h-7"/>',
 filme:'<path d="M3 5h18v14H3zM7 5v14M17 5v14M3 9.700h4M3 14.300h4M17 9.700h4M17 14.300h4"/>',
 monitor:'<path d="M3 4h18v12H3zM12 16v4M8 20h8"/>',
 etiqueta:'<path d="M4 4h8l9 9-8 8-9-9z"/><circle cx="8.500" cy="8.500" r="1.500"/>',
 olho:'<path d="M2 12s3.600-6 10-6 10 6 10 6-3.600 6-10 6S2 12 2 12z"/><circle cx="12" cy="12" r="2.600"/>',
 olhoFechado:'<path d="M3 4l18 16M9.500 6.300A11 11 0 0 1 22 12a16 16 0 0 1-3.600 4M5.500 8A15 15 0 0 0 2 12s3.600 6 10 6c1.300 0 2.500-.2 3.600-.6"/>',
 faders:'<path d="M5 2.500v8M5 16v5.500M12 2.500v4M12 12v9.500M19 2.500v9M19 17v4.500"/><circle cx="5" cy="13.200" r="2.600"/><circle cx="12" cy="9.200" r="2.600"/><circle cx="19" cy="14.200" r="2.600"/>',
 teclas:'<rect x="1.500" y="5" width="21" height="14" rx="1.500"/><path d="M5 9h.5M8.500 9h.5M12 9h.5M15.500 9h.5M19 9h.5M5 12h.5M8.500 12h.5M12 12h.5M15.500 12h.5M19 12h.5M7.500 15.500h9" stroke-width="2"/>',barrasV:'<path d="M3 21V13h3.500v8zM10 21V9h3.500v12zM17 21V3h3.500v18zM2 21h20"/>',pastaC:'<path fill="#ffc02e" stroke="none" d="M2 5.500h7l2.500 2.700H22V20H2z"/>',
 desfazC:'<path d="M4.500 7.500A9 9 0 1 1 3 12M4 3v5h5"/>',mouse:'<rect x="6" y="2.500" width="12" height="19" rx="6"/><path d="M12 2.500V10M6 10h12"/>',
 chip:'<rect x="5" y="5" width="14" height="14" rx="1.500"/><rect x="9.500" y="9.500" width="5" height="5" rx=".8"/><path d="M8.500 5V2M12 5V2M15.500 5V2M8.500 22v-3M12 22v-3M15.500 22v-3M5 8.500H2M5 12H2M5 15.500H2M22 8.500h-3M22 12h-3M22 15.500h-3"/>',
 sincro:'<path d="M3.500 10.500A8.800 8.800 0 0 1 20 8M20.500 13.500A8.800 8.800 0 0 1 4 16M20.500 3v5.200h-5.200M3.500 21v-5.200h5.200"/>',
 pulso:'<rect x="2" y="4" width="20" height="15.500" rx="1.500"/><path d="M5 12h3.500l2-4 3 7.500 2-3.500H19"/>',escudo:'<path stroke="#35d768" d="M12 2 4 5v6.500c0 5 3.400 8.700 8 10.500 4.600-1.800 8-5.500 8-10.500V5zM8.300 12l2.700 2.700 4.800-5.200"/>',
 aviso:'<path d="M12 3 1.800 21h20.400zM12 9.500v6M12 17.800v.6"/>',duplicar:'<rect x="8" y="8" width="13" height="13" rx="1.500"/><path d="M16 8V3H3v13h5"/>',botoes:'<rect x="3" y="3" width="7.500" height="7.500" rx="1"/><rect x="13.500" y="3" width="7.500" height="7.500" rx="1"/><rect x="3" y="13.500" width="7.500" height="7.500" rx="1"/><rect x="13.500" y="13.500" width="7.500" height="7.500" rx="1"/>',
 tocarPausar:'<path fill="currentColor" stroke="none" d="M2 4v16l10-8z"/><path d="M15.500 4.500v15M20.500 4.500v15" stroke-width="2.800"/>',
 disco:'<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.700 3.600 3 8 3s8-1.300 8-3V6M4 12c0 1.700 3.600 3 8 3s8-1.300 8-3"/>',
 recortar:'<path d="M7 2v15h15M2 7h15v15"/>',
 pararQ:'<path d="M5 5h14v14H5z" fill="currentColor"/>',
 cursor:'<path d="M6 3l12 11-5.500.6L15.500 21l-2.600 1-3-6.300L6 19z" fill="currentColor"/>',
 mao:'<path d="M8 12V5.500a1.500 1.500 0 0 1 3 0V11V4a1.500 1.500 0 0 1 3 0v7V5.500a1.500 1.500 0 0 1 3 0V14c0 4-2 7-5.500 7S7 19 5.500 16L3.800 12.800a1.400 1.400 0 0 1 2.400-1.400z"/>',
 lupaMais:'<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500 21 21M10.500 7.500v6M7.500 10.500h6"/>',
 lupaMenos:'<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500 21 21M7.500 10.500h6"/>',
 grade:'<path d="M3 4h18v16H3zM9 4v16M15 4v16M3 9.500h18M3 14.700h18"/>',
 ima:'<path d="M5 12a7 7 0 0 1 14 0v7h-4v-7a3 3 0 0 0-6 0v7H5zM5 16h4M15 16h4"/>',
 gravar:'<circle cx="12" cy="12" r="8" fill="#ff4d5e" stroke="none"/>',
 mudo:'<path d="M4 9v6h4l5 4V5L8 9z" fill="currentColor"/><path d="m16.500 9.500 5 5M21.500 9.500l-5 5"/>',
 automacao:'<path d="M3 17l5-6 5 3 7-9"/><circle cx="8" cy="11" r="1.800"/><circle cx="13" cy="14" r="1.800"/><circle cx="20" cy="5" r="1.800"/>',
 mesa:'<path d="M5 20v-8M9.500 20V6M14 20v-6M18.500 20V4"/>',
 teclado:'<path d="M3 5h18v14H3zM8 5v14M13 5v14M18 5v14M6.500 5v7h3V5M11.500 5v7h3V5"/>',
 esq:'<path d="m15 5-7 7 7 7"/>',dir:'<path d="m9 5 7 7-7 7"/>',cubo:'<path d="M12 2.500 20.500 7v10L12 21.500 3.500 17V7zM3.500 7 12 11.700 20.500 7M12 11.700v9.800"/>',mover:'<path d="M12 2.500v19M2.500 12h19M9.500 5 12 2.500 14.500 5M9.500 19 12 21.500 14.500 19M5 9.500 2.500 12 5 14.500M19 9.500 21.500 12 19 14.500"/>',diagonal:'<path d="M4 20 20 4M13.500 4H20v6.500M4 13.500V20h6.500"/>',trajeto:'<circle cx="4.500" cy="18" r="2.300"/><circle cx="19.500" cy="6" r="2.300"/><path d="M6.500 16.500c3-1.500 1.500-9.500 10.700-10" stroke-dasharray="2.500 2.600"/>',curvaP:'<circle cx="4" cy="17" r="2.200"/><circle cx="12" cy="7.500" r="2.200"/><circle cx="20" cy="13" r="2.200"/><path d="M5 15c1-3 2.500-5.800 5-7M14.200 7.700c2 .4 3.600 1.600 4.700 3.300"/>',toque:'<path d="M8 12.500V5a1.700 1.700 0 0 1 3.400 0v6l5.800 1.300c1.500.4 2.300 1.500 2.100 3l-.8 6.200H10L5 15.500c-1-1.300.5-3 2-2zM5.500 6.500A4.500 4.500 0 0 1 14 5"/>',enquadrar:'<path d="M3.500 8.500v-5h5M15.500 3.500h5v5M20.500 15.500v5h-5M8.500 20.500h-5v-5"/>',movs:'<path d="M4 15a8 8 0 0 1 12.500-8.500M20 9a8 8 0 0 1-12.500 8.500M16.700 2.500v4.200h-4.200M7.300 21.500v-4.200h4.200"/>',alvo:'<circle cx="12" cy="12" r="7.500"/><circle cx="12" cy="12" r="2.500" fill="currentColor"/><path d="M12 1.500v4M12 18.500v4M1.500 12h4M18.500 12h4"/>',exportar:'<path d="M8 9H4v12h16V9h-4M12 15V2.500M7.500 7 12 2.500 16.500 7"/>',pastaMais:'<path d="M2.500 20V4h7l2.500 3h9.500v13zM12 10.500v6M9 13.500h6"/>',duplo:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',camadas:'<path d="M12 3 2.5 8 12 13l9.500-5z"/><path d="m2.500 12 9.500 5 9.500-5M2.500 16 12 21l9.500-5"/>',
 nota:'<path d="M9 17.500V5l11-2v12.500"/><path d="M9 9l11-2"/><ellipse cx="6" cy="17.700" rx="3" ry="2.600"/><ellipse cx="17" cy="15.700" rx="3" ry="2.600"/>',
 notaCheia:'<g fill="currentColor"><path d="M8 5.200 21 2v14h-2.600V8L10.600 9.800V18H8z"/><ellipse cx="6.300" cy="18.300" rx="4" ry="3.400"/><ellipse cx="17" cy="16.300" rx="4" ry="3.400"/></g>',
 mic:'<rect x="8.500" y="2.500" width="7" height="12" rx="3.500"/><path d="M5 11.500a7 7 0 0 0 14 0M12 18.500V22M8.500 22h7"/>',
 violao:'<path d="M21 3l-3 .6-6.500 6.500M13.800 12.500 20.400 6 21 3"/><path d="M11.500 10.100c-1.500-1.200-3.800-.8-4.700 1-.4.900-1 1.200-1.900 1.400-2.600.7-3.300 4.100-1.200 6.500 2.200 2.300 5.700 1.800 6.500-.8.300-1 .6-1.500 1.500-1.900 1.900-.9 2.700-2.600 2.100-3.800z"/><circle cx="8.300" cy="15.700" r="1.500"/>',
 imagem:'<rect x="2.500" y="4" width="19" height="16" rx="1.500"/><path d="m3 18 6-6.500 4.500 4.500 3-3 4.500 4.500"/><circle cx="8" cy="8.500" r="1.200"/>',
 coracao:'<path d="M12 20.500S2.800 15 2.800 8.800C2.800 5.900 5 4 7.400 4 9.500 4 11.200 5.200 12 7c.8-1.800 2.500-3 4.600-3 2.400 0 4.600 1.900 4.600 4.800 0 6.200-9.200 11.700-9.200 11.700z"/>',
 mega:'<path d="M3 10v4.500h3.500L19 19V5L6.500 10zM7.500 14.500 9 20h2.800l-1.300-4.700M21.500 10.500v3"/>',
 fone:'<path d="M4 18v-5a8 8 0 0 1 16 0v5"/><rect x="3.500" y="14" width="4" height="7" rx="1.500"/><rect x="16.500" y="14" width="4" height="7" rx="1.500"/>',
 ondas:'<path d="M2 10.500v3M5 8v8M8 10v4M11 3.500v17M14 7v10M17 5v14M20 9.500v5M22.500 11v2"/>',
 mais:'<path d="M12 4v16M4 12h16"/>',busca:'<circle cx="10.500" cy="10.500" r="7"/><path d="m16 16 5.500 5.500"/>',
 seta:'<path d="M21 12H3.500M10 5l-7 7 7 7"/>',setaD:'<path d="M3 12h17.500M14 5l7 7-7 7"/>',baixo:'<path d="m5 9 7 7 7-7"/>',
 tocar:'<path fill="currentColor" stroke="none" d="M7 4.500v15L20 12z"/>',pausar:'<path fill="currentColor" stroke="none" d="M6 4.500h4v15H6zM14 4.500h4v15h-4z"/>',
 antes:'<path fill="currentColor" stroke="none" d="M20.500 4v16L8 12zM4 4h3v16H4z"/>',depois:'<path fill="currentColor" stroke="none" d="M3.500 4v16L16 12zM17 4h3v16h-3z"/>',
 x:'<path d="m5 5 14 14M19 5 5 19"/>',certo:'<path d="m4.500 12.500 5 5 10-11"/>',lapis:'<path fill="currentColor" stroke="none" d="m4 16.500 10.500-10.500 3.500 3.500L7.500 20H4zM16 4.500l1.500-1.500 3.500 3.500-1.500 1.500z"/>',
 pasta:'<path d="M2.500 19V6.500A2 2 0 0 1 4.500 4.500h4.300l2.400 3h8.300a2 2 0 0 1 2 2V19a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2z"/>',
 relogio:'<circle cx="12" cy="12" r="9.500"/><path d="M12 6v6l4 2.500"/>',som:'<path d="M3 9v6h4l6 5V4L7 9z"/><path d="M16.500 8.500a5 5 0 0 1 0 7M19 5.500a9 9 0 0 1 0 13"/>',menos:'<path d="M4 12h16"/>',
 pontos:'<g fill="currentColor" stroke="none"><circle cx="4" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="20" cy="12" r="2"/></g>',
 ajuda:'<circle cx="12" cy="12" r="10"/><path d="M8.800 9.200c0-2 1.500-3.200 3.300-3.200s3.200 1.100 3.200 2.900c0 2.300-3.200 2.500-3.200 4.900"/><circle cx="12.100" cy="17.400" r=".6" fill="currentColor"/>',
 troca:'<path d="M3 8h17M16 4l4.500 4L16 12M21 16.500H4M8 12.500l-4.500 4 4.500 4"/>',suave:'<path d="M3 9c3-4 6 3 9.500 0S19 6 21.500 8M3 16c3-4 6 3 9.500 0s6.500-3 9-1"/>',
 tela:'<rect x="2.500" y="4" width="19" height="13" rx="1.500"/><path d="M12 17v4M7 21h10"/>',girarE:'<path d="M4 4v6h6"/><path d="M4.500 10a8.500 8.500 0 1 1-.5 5"/>',girarD:'<path d="M20 4v6h-6"/><path d="M19.500 10a8.500 8.500 0 1 0 .5 5"/>',
 lixo:'<path d="M4 6.500h16M9 6V3.500h6V6M6 6.500 7 21h10l1-14.500M10 10.500v7M14 10.500v7"/>',texto:'<path d="M6 2.500h8l5 5V21.500H6zM14 2.500V8h5M9 12h7M9 16h7"/>',baixar:'<path d="M12 3v13M6 11l6 6 6-6M4 21h16"/>',pessoas:'<circle cx="9" cy="8" r="4"/><path d="M2 21c0-4.500 3-7 7-7s7 2.500 7 7M16 4.500a4 4 0 0 1 0 7M18.500 14.500c2.300 1 3.500 3.300 3.500 6.500"/>',
 tesoura:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.500 7.800 21 17M8.500 16.200 21 7"/>',brilho:'<path fill="currentColor" stroke="none" d="M9.500 5.500 11.700 11.300 17.500 13.500 11.700 15.700 9.500 21.500 7.300 15.700 1.500 13.500 7.300 11.300zM18.500 2l1.100 3 3 1.100-3 1.100-1.100 3-1.100-3-3-1.100 3-1.100z"/>',alcas:'<g fill="currentColor" stroke="none"><circle cx="8" cy="5" r="2"/><circle cx="16" cy="5" r="2"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="8" cy="19" r="2"/><circle cx="16" cy="19" r="2"/></g>',lista:'<path d="M3 6h18M3 12h18M3 18h18"/>',ajustes:'<path d="M2 5h8M16 5h6M2 12h3M11 12h11M2 19h10M18 19h4"/><circle cx="13" cy="5" r="2.600"/><circle cx="8" cy="12" r="2.600"/><circle cx="15" cy="19" r="2.600"/>',caixa:'<ellipse cx="12" cy="10" rx="9" ry="3.500"/><path d="M3 10v8c0 2 4 3.500 9 3.500s9-1.500 9-3.500v-8M7 13.500v7M12 14v7.500M17 13.500v7M20.500 2.500 11 9M4 3l6.500 6"/>',subir:'<path d="M12 16V3M6.500 8.500 12 3l5.500 5.500M3 15v5.500h18V15"/>',colar:'<path d="M8 4H5v17h14V4h-3"/><rect x="8" y="2" width="8" height="5" rx="1"/>',desfaz:'<path d="M8 4 3 9l5 5M3 9h11a6 6 0 0 1 6 6v3"/>',refaz:'<path d="m16 4 5 5-5 5M21 9H10a6 6 0 0 0-6 6v3"/>',ampliar:'<path d="M3 8V3h5M16 3h5v5M21 16v5h-5M8 21H3v-5"/>',repetir:'<path d="M4 11V9a3 3 0 0 1 3-3h13M17 2.500 20.500 6 17 9.500M20 13v2a3 3 0 0 1-3 3H4M7 14.500 3.500 18 7 21.500"/>',balao:'<path d="M3 4h18v13H9l-5 4v-4H3z"/><path d="M8 10.500h.01M12 10.500h.01M16 10.500h.01" stroke-width="2.600"/>',barras:'<path d="M4 20v-4M9 20v-8M14 20V8M19 20V4" stroke-width="2.400"/>',info:'<circle cx="12" cy="12" r="9.500"/><path d="M12 11v6M12 7h.01" stroke-width="2.400"/>',disquete:'<path d="M3 3h14l4 4v14H3zM7 3v6h9V3M7 21v-8h10v8"/>',arqSom:'<path d="M5 2h10l5 5v15H5zM15 2v5h5M9 13v3M12 11v7M15 13v3"/>',
 opiniao:'<path d="M3 4h18v13H10l-5 4v-4H3z"/>',engrenagem:'<circle cx="12" cy="12" r="3.300"/><path d="M10.200 2h3.600l.6 2.900 1.900.8 2.500-1.700 2.500 2.500-1.700 2.500.8 1.900 2.900.6v3.600l-2.900.6-.8 1.900 1.700 2.500-2.500 2.500-2.500-1.700-1.900.8-.6 2.900h-3.600l-.6-2.900-1.900-.8-2.500 1.700-2.500-2.500 1.700-2.500-.8-1.900L.900 14.600V11l2.900-.6.800-1.900L2.900 6l2.500-2.500 2.500 1.700 1.900-.8z" transform="translate(1.100 .3) scale(.91)"/>'
};
const ico=(n,t=24,e=1.7)=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('class','i-'+n);s.setAttribute('viewBox','0 0 24 24');s.setAttribute('width',t);s.setAttribute('height',t);s.setAttribute('fill','none');s.setAttribute('stroke','currentColor');s.setAttribute('stroke-width',e);s.setAttribute('stroke-linecap','round');s.setAttribute('stroke-linejoin','round');s.setAttribute('aria-hidden','true');s.innerHTML=D[n]||'';return s};
const tempo=(s,dois)=>{if(!Number.isFinite(s))return dois?'--:--':'–';s=Math.round(s);const m=Math.floor(s/60);return (dois?String(m).padStart(2,'0'):m)+':'+String(s%60).padStart(2,'0')};
let senha='';
async function pedir(rota,corpo){
  const op={};
  if(corpo!==undefined){
    if(!senha)senha=(await (await fetch('/api/r53/vozes')).json()).csrf;
    op.method='POST';op.headers={'X-ORFEU-R53':senha};
    if(corpo instanceof FormData)op.body=corpo;else{op.headers['Content-Type']='application/json';op.body=JSON.stringify(corpo)}
  }
  let r;try{r=await fetch('/api/r53/'+rota,op)}catch(_){throw Error('O ORFEU não respondeu. Tente de novo.')}
  const d=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(d.erro||'Não consegui concluir.');
  if(d.csrf)senha=d.csrf;return d;
}
async function outro(rota,corpo,cabecalhos){
  const r=await fetch(rota,corpo===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json',...cabecalhos},body:JSON.stringify(corpo)});
  const d=await r.json().catch(()=>({}));if(!r.ok||d.erro)throw Error(d.erro||d.error||'Não consegui concluir.');return d;
}
/* ondas: vêm do próprio áudio; sem áudio, a linha fica reta */
const cacheOnda=new Map();
function lerOnda(url,n,de,ate){const t=ate>de?`&inicio=${de.toFixed(3)}&fim=${ate.toFixed(3)}`:'',k=url+'|'+n+t;if(!cacheOnda.has(k))cacheOnda.set(k,pedir('onda?n='+n+t+'&url='+encodeURIComponent(url)).catch(()=>null));return cacheOnda.get(k)}
function onda(url,{n=80,cor='#00e5d4',grosso=.46,aoLer,de,ate}={}){
  const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('class','of-onda');s.setAttribute('viewBox',`0 0 ${n} 100`);s.setAttribute('preserveAspectRatio','none');s.setAttribute('aria-hidden','true');
  const pinta=p=>{let d='';for(let i=0;i<n;i++){const a=Math.max(5,(p?p[i]:0)*49);d+=`M${i+.5} ${50-a}V${50+a}`}s.innerHTML=`<path d="${d}" stroke="${cor}" stroke-width="${grosso}" stroke-linecap="butt" fill="none"/>`};
  pinta(null);
  if(url){const obs=new IntersectionObserver(v=>{if(!v.some(x=>x.isIntersecting))return;obs.disconnect();lerOnda(url,n,de,ate).then(d=>{if(d){pinta(d.picos);aoLer?.(d.duracao)}})});obs.observe(s)}
  return s;
}
/* capa: imagem de verdade ou arte abstrata derivada do nome */
const TONS=[[174,'#00e6d0'],[36,'#ffb020'],[285,'#c04dff'],[215,'#1f7bff'],[338,'#ff3f7f'],[128,'#25e05a']];
function arte(nome,indice){
  let x=0;for(const c of String(nome))x=(x*31+c.codePointAt(0))>>>0;const [mat]=TONS[(indice??x)%TONS.length];
  const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 380 270');s.setAttribute('preserveAspectRatio','xMidYMid slice');s.setAttribute('aria-hidden','true');
  const id='of'+x+'-'+Math.random().toString(36).slice(2,7);let fios='';
  const curva=(k,o)=>{let d='';for(let i=0;i<=38;i++){const u=i/38*Math.PI*2,y=150-28*Math.sin(u*.8+o)-(30+k*2.2)*Math.sin(u*.9+o*1.7+k*.055)*Math.cos(u*.35+k*.03);d+=(i?'L':'M')+(i*10)+' '+y.toFixed(1)}return d};
  for(let f=0;f<3;f++)for(let k=0;k<17;k++)fios+=`<path d="${curva(k,f*1.35+(x%7)*.3)}" stroke="hsl(${mat+f*5} 95% ${52+k}%)" stroke-opacity="${(.10+k*.018).toFixed(3)}" stroke-width="${k>14?1.8:.9}" fill="none"/>`;
  s.innerHTML=`<defs><radialGradient id="${id}" cx=".5" cy=".55" r=".8"><stop offset="0" stop-color="hsl(${mat} 85% 24%)"/><stop offset="1" stop-color="hsl(${mat} 80% 6%)"/></radialGradient></defs><rect width="380" height="270" fill="url(#${id})"/>${fios}`;
  return s;
}
function capa(x,estilo,cls='',indice){
  const d=h('div.of-capa',{style:estilo,class:cls});
  if(x?.capa){const i=h('img',{src:x.capa,alt:'',loading:'lazy'});const t=x.capa_ajuste;if(t)i.style.cssText=`object-position:${t.x}% ${t.y}%;transform:rotate(${t.rotation}deg) scale(${t.zoom})`;i.onerror=()=>i.replaceWith(arte(x.nome||'',indice));d.append(i)}
  else d.append(arte(x?.nome||'',indice));
  return d;
}
/* menus, avisos, janelas */
let menuAberto=null;
const fecharMenu=()=>{menuAberto?.remove();menuAberto=null};
function menu(alvo,itens){
  fecharMenu();const z=escala();const m=menuAberto=h('div.of-menu',{role:'menu'},itens.filter(Boolean).map(i=>i==='-'?h('hr'):h('button',{role:'menuitem',class:i.perigo?'perigo':'',onclick:()=>{fecharMenu();i.acao()}},i.icone&&ico(i.icone,22),i.nome)));
  document.body.append(m);const r=alvo.getBoundingClientRect(),b=m.getBoundingClientRect();
  m.style.left=Math.max(8,Math.min(innerWidth-b.width-8,r.right-b.width))/z+'px';m.style.top=(r.bottom+b.height+8>innerHeight?Math.max(8,r.top-b.height-6):r.bottom+6)/z+'px';m.querySelector('button')?.focus();
}
document.addEventListener('pointerdown',e=>{if(menuAberto&&!menuAberto.contains(e.target))fecharMenu()},true);
document.addEventListener('keydown',e=>{if(!menuAberto)return;if(e.key==='Escape')fecharMenu();if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();const b=[...menuAberto.querySelectorAll('button')];b[(b.indexOf(document.activeElement)+(e.key==='ArrowDown'?1:b.length-1))%b.length].focus()}});
let relogioAviso;
function avisar(t,erro){document.querySelector('.of-aviso')?.remove();const a=h('div.of-aviso',{role:erro?'alert':'status',class:erro?'erro':''},String(t?.message||t)),sob=[...document.querySelectorAll('dialog[open]')].at(-1);if(sob)a.style.zoom=1;(sob||document.body).append(a);clearTimeout(relogioAviso);relogioAviso=setTimeout(()=>a.remove(),erro?7000:4000)}
const tentar=fn=>async(...a)=>{try{return await fn(...a)}catch(e){avisar(e,true)}};
function dialogo(titulo,...filhos){const d=h('dialog.of-dialogo',{'aria-label':titulo,onclose:()=>d.remove()},h('h2',null,titulo),filhos);document.body.append(d);d.showModal();return d}
function perguntar(titulo,texto,acao,{perigo=false}={}){return new Promise(ok=>{const d=dialogo(titulo,h('p',null,texto),h('div.of-acoes',null,h('button.of-b2',{onclick:()=>{d.close();ok(false)}},'Cancelar'),h('button.of-b1',{class:perigo?'perigo':'',onclick:()=>{d.close();ok(true)}},acao)));d.addEventListener('cancel',()=>ok(false))})}
function marcar(texto,valor=false,aoMudar){const c=h('span.of-check',null,ico('certo',24,3.2));const b=h('button.of-marcar',{role:'checkbox',onclick:()=>{b.valor=!b.valor;pinta();aoMudar?.(b.valor)}},c,h('span',null,texto));const pinta=()=>{c.classList.toggle('on',b.valor);b.setAttribute('aria-checked',b.valor)};b.valor=valor;pinta();return b}
function escolherArquivos(aceita,varios,fn){const i=h('input',{type:'file',accept:aceita,multiple:varios,style:'display:none',onchange:()=>{fn([...i.files]);i.remove()}});document.body.append(i);i.click()}
function barra(valor,aoMudar,rotulo){
  const i=h('i'),b=h('b'),t=h('div.of-barra',{role:'slider',tabIndex:0,'aria-label':rotulo,'aria-valuemin':0,'aria-valuemax':100},i,b);
  t.valor=v=>{v=Math.max(0,Math.min(1,v||0));t.v=v;i.style.width=b.style.left=v*100+'%';t.setAttribute('aria-valuenow',Math.round(v*100))};
  const mover=e=>{const r=t.getBoundingClientRect();t.valor((e.clientX-r.left)/r.width);aoMudar(t.v)};
  t.addEventListener('pointerdown',e=>{t.setPointerCapture(e.pointerId);mover(e);t.onpointermove=mover});t.addEventListener('pointerup',()=>t.onpointermove=null);
  t.addEventListener('keydown',e=>{const p={ArrowLeft:-.02,ArrowRight:.02}[e.key];if(p){e.preventDefault();t.valor(t.v+p);aoMudar(t.v)}});
  t.valor(valor);return t;
}
/* posição com as ondas do áudio: dá para ver onde há som e clicar ali */
function barraOnda(aoMudar,rotulo){
  const t=barra(0,aoMudar,rotulo),c=h('canvas'),dica=h('em');t.classList.add('of-bonda');t.append(c,dica);
  let picos=null,url,largo=0,dur=0;const base=t.valor;
  const pinta=()=>{
    const w=t.clientWidth,a=t.clientHeight;if(!w)return;const k=devicePixelRatio*escala();if(largo!==w*k){largo=w*k;c.width=w*k;c.height=a*k}
    const g=c.getContext('2d');g.setTransform(k,0,0,k,0,0);g.clearRect(0,0,w,a);if(!picos)return;
    const passo=5,n=Math.floor(w/passo);for(let i=0;i<n;i++){let v=0;for(let j=Math.floor(i/n*picos.length);j<=Math.min(picos.length-1,Math.max(Math.floor(i/n*picos.length),Math.ceil((i+1)/n*picos.length)-1));j++)v=Math.max(v,picos[j]);
      const y=v<.012?1:Math.max(2,v**.8*(a/2-3));g.fillStyle=(i+.5)/n<=t.v?'#00fae1':v<.012?'#35505a':'#5d8790';g.fillRect(i*passo+1,a/2-y,3,y*2)}
  };
  t.valor=v=>{const x=t.v;base(v);if(Math.abs((x||0)-t.v)*(t.clientWidth||1)>=.5||!picos)pinta()};
  t.som=(u,d)=>{dur=d||0;if(u===url)return;url=u;picos=null;t.classList.remove('com');pinta();if(u)lerOnda(u,400).then(o=>{if(url!==u||!o)return;picos=o.picos;t.classList.add('com');pinta()})};
  t.addEventListener('pointermove',e=>{const r=t.getBoundingClientRect(),v=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width));dica.textContent=dur?tempo(v*dur):'';dica.style.left=v*100+'%'});
  new ResizeObserver(pinta).observe(t);return t;
}
/* escala: as imagens têm 1672 x 941; a janela menor ou maior mantém a proporção */
const escala=()=>parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--of-z'))||1;
function medir(){document.documentElement.style.setProperty('--of-z',Math.max(.55,Math.min(2.4,Math.min(innerWidth/1672,innerHeight/941)*(+document.documentElement.dataset.escala||1))).toFixed(4))}
addEventListener('resize',medir);medir();
/* texto que não cabe: usa a segunda linha, com letra pouco menor, antes de cortar; o nome inteiro fica na dica.
   Só mede o que está à vista e lê tudo antes de escrever: a fila de verdade passa de 900 linhas. */
const CAIXA='.trab,.arq,.pista,.perfil,.fav,.ref,.inst,.amostra,.item,.nome,.par>div,.cab1,.capa1,.lx,#of-player,.of-cartao,.n,.mlista,.fichas>*,.etqs>*,.esc>*';
const aVista=new Set(),porMedir=new Set();let marcado=0;
function duasLinhas(e,t){
  e.classList.add('of-duas');
  const alto=Math.min(e.parentElement.closest(CAIXA)?.clientHeight||1e4,e.classList.contains('of-curto')?74:1e4,+getComputedStyle(e).getPropertyValue('--alto')||1e4)-2;
  for(const k of [1,.9,.8,.7,.62,.55,.48]){const n=Math.max(22,t*k);e.style.fontSize=n+'px';if(n===22||e.scrollHeight<=e.clientHeight+3&&e.offsetHeight<=alto)break}
}
function caberTudo(){
  marcado=0;const v=[...porMedir].filter(e=>e.isConnected);porMedir.clear();
  for(const e of v)if(e.style.fontSize||e.classList.contains('of-duas')){e.classList.remove('of-duas');e.style.fontSize=''}
  const r=document.createRange(),m=v.map(e=>{const l=e.getBoundingClientRect().width;r.selectNodeContents(e);return {e,l,q:r.getBoundingClientRect().width,t:parseFloat(getComputedStyle(e).fontSize)}}).filter(x=>x.l&&x.q>x.l+.05);
  for(const {e,l,q,t} of m){
    if(!e.title||e.dica){e.title=e.textContent;e.dica=true}
    const k=l/q;if(k>=.85&&t*k>=22)e.style.fontSize=t*k*.985+'px';else duasLinhas(e,t);
  }
}
const medirDepois=e=>{porMedir.add(e);if(!marcado)marcado=requestAnimationFrame(caberTudo)};
const olho=new IntersectionObserver(l=>{for(const x of l){if(x.isIntersecting){aVista.add(x.target);medirDepois(x.target)}else{aVista.delete(x.target);if(!x.target.isConnected)olho.unobserve(x.target)}}});
const tudoDeNovo=()=>aVista.forEach(medirDepois);
addEventListener('resize',tudoDeNovo);document.fonts?.ready.then(tudoDeNovo);
new MutationObserver(l=>{for(const m of l){
  const dono=m.target.classList?.contains('of-corta')&&m.target;if(dono){if(aVista.has(dono))medirDepois(dono);continue}
  for(const n of m.addedNodes)if(n.nodeType===1){if(n.classList.contains('of-corta'))olho.observe(n);if(n.firstElementChild)n.querySelectorAll('.of-corta').forEach(e=>olho.observe(e))}
}}).observe(document.documentElement,{childList:true,subtree:true});
/* tocador: usa o mesmo áudio do programa inteiro */
const O=()=>window.__ORFEU;let lista=[],atual=null,externo=null;
/* o Estúdio entrega aqui o seu próprio transporte: {estado(),alternar(),ir(s),passo(n),item} */
function usarExterno(x){externo=x;if(x)document.querySelector('#audio').pause();if(P){P.de=P.on=undefined;pintarPlayer()}}
const estadoAtual=()=>externo?externo.estado():O().mediaState();
function tocarItem(x,outros){if(!x?.url)return;if(externo){externo.parar();usarExterno(null)}if(outros)lista=outros.filter(y=>y.url);
  const au=document.querySelector('#audio'),antes=O().mediaState(),onde=x.junto&&atual?.junto===x.junto&&antes.url===atual.url&&antes.url!==x.url?antes.currentTime:0;   // pistas da mesma música seguem do mesmo ponto, para comparar
  atual=x;au.__of=true;O().tocar(x.url,x.nome);if(onde){const vai=()=>{if(atual===x&&onde<au.duration-.1)au.currentTime=onde};au.readyState&&au.src.endsWith(x.url)?vai():au.addEventListener('loadedmetadata',vai,{once:true})}pintarPlayer()}
function botaoTocar(x,tam=35,outros,rotulo){
  const b=h('button.of-tocar',{style:`--t:${tam}px`,disabled:!x?.url,onclick:e=>{e.stopPropagation();tocarItem(x,typeof outros==='function'?outros():outros)}});b.x=x;b.t=tam;b.rotulo=rotulo||x?.nome||'';pintarBotao(b);return b}
function pintarBotao(b){const s=O()?.mediaState(),on=s&&s.url===b.x?.url&&!s.paused;if(b.on===on)return;b.on=on;b.replaceChildren(ico(on?'pausar':'tocar',b.t*.62));b.setAttribute('aria-label',(on?'Pausar ':'Tocar ')+b.rotulo)}
let P=null;
function montarPlayer(){
  const pp=h('button.of-pp',{onclick:()=>externo?externo.alternar():O().toggleMedia()}),passo=n=>{if(externo){externo.passo(n);return}const i=lista.findIndex(x=>x.url===O().mediaState().url);const x=lista[i+n];if(x)tocarItem(x);else if(n<0)document.querySelector('#audio').currentTime=0};
  const au=document.querySelector('#audio');
  const pos=barraOnda(v=>{if(externo){externo.ir(v*externo.estado().duration);return}if(Number.isFinite(au.duration))au.currentTime=v*au.duration},'Posição da música'),vol=barra(au.volume,v=>{au.volume=v},'Volume');
  P={pp,pos,vol,cap:h('div.of-pcapa'),nome:h('div.of-pnome.of-corta',null,'Nada tocando'),tempo:h('div.of-ptempo',null,'0:00 / 0:00'),fav:h('button',{'aria-label':'Favoritar o que está tocando',onclick:()=>{if(atual?.id)window.OF.favoritar(atual)}})};
  const e=h('footer',{id:'of-player','aria-label':'Tocador'},h('button',{'aria-label':'Anterior',onclick:()=>passo(-1)},ico('antes',33)),pp,h('button',{'aria-label':'Próxima',onclick:()=>passo(1)},ico('depois',33)),h('div.of-risco',{style:'margin-left:31px'}),P.cap,P.nome,pos,P.tempo,h('div.of-risco'),
    h('div.of-vol',null,ico('som',27),h('button',{'aria-label':'Diminuir volume',onclick:()=>{au.volume=Math.max(0,au.volume-.1)}},ico('menos',19,2.4)),vol,h('button',{'aria-label':'Aumentar volume',onclick:()=>{au.volume=Math.min(1,au.volume+.1)}},ico('mais',19,2.4))),P.fav);
  document.querySelector('#player').after(e);
  addEventListener('orfeu:player-state',pintarPlayer);addEventListener('orfeu:player-position',pintarPlayer);au.addEventListener('volumechange',()=>vol.valor(au.volume));
  au.addEventListener('ended',()=>passo(1));pintarPlayer();
}
function pintarPlayer(){
  if(!P)return;const s=estadoAtual(),on=!s.paused;if(externo)atual=externo.item;
  if(P.on!==on){P.on=on;P.pp.replaceChildren(ico(on?'pausar':'tocar',34));P.pp.setAttribute('aria-label',on?'Pausar':'Tocar')}
  if(!externo&&(!s.url||atual?.url!==s.url))atual=lista.find(x=>x.url===s.url)||(s.url?{url:s.url,nome:s.name}:atual);
  if(P.de!==atual){P.de=atual;const nm=atual?(atual.musica?atual.nome+' • '+atual.musica.replace(/\.[a-z0-9]{2,4}$/i,''):atual.nome):'Nada tocando';P.nome.textContent=nm;P.nome.title=atual?nm:'';P.cap.style.backgroundImage='';P.cap.replaceChildren(...(atual?[capa(atual,'width:100%;height:100%')]:[]))}
  P.pos.som(externo?externo.item?.url:s.url,s.duration);P.pos.valor(s.duration?s.currentTime/s.duration:0);P.tempo.textContent=tempo(s.currentTime)+' / '+tempo(s.duration||0);
  if(P.f!==!!atual?.favorito||!P.fav.firstChild){P.f=!!atual?.favorito;P.fav.replaceChildren(icoCoracao(P.f,33))}
  /* só os botões que estão na tela: guardar uma lista deles segurava na memória cada tela já redesenhada */
  document.querySelectorAll('.of-tocar').forEach(pintarBotao);
}
const icoCoracao=(on,t)=>{const s=ico('coracao',t,1.7);if(on){s.style.color='#00fae1';s.querySelector('path').setAttribute('fill','currentColor')}return s};
/* barra superior */
const NAV=[['compositor','Músicas'],['roteiro','Áudios'],['dj','DJ'],['beatbox','Beatbox'],['smr','ASMR'],['ferramentas','Ferramentas'],['bibliotecaR5','Biblioteca']];
const GRUPO={versoesR5:'compositor',mixer:'compositor',video:'compositor',voz:'roteiro',clonagem:'roteiro',codigo:'dj',remixVersoesR5:'dj',qualidade:'ferramentas',lab:'ferramentas',motores:'ferramentas',orquestrador:'ferramentas',treino:'ferramentas',inicio:'ferramentas',biblioteca:'ferramentas',bibliotecaTecnica:'ferramentas',mineracaoR5:'ferramentas',revisaoR5:'ferramentas'};
let ajudaDaTela={};
function montarTopo(){
  const janela=h('div.of-janela',null,['min','max','close'].map((id,i)=>h('button',{'aria-label':['Minimizar','Maximizar ou restaurar','Fechar'][i],onclick:()=>document.querySelector(`.window-controls [data-win=${id}]`)?.click()},ico(['menos','x','x'][i],22))));
  janela.children[1].replaceChildren(h('span',{style:'width:17px;height:15px;border:1.8px solid currentColor;display:block'}));
  const nav=h('nav',{'aria-label':'Áreas do ORFEU'},NAV.map(([id,n])=>h('button',{'data-of':id,onclick:e=>id==='ferramentas'?menuFerramentas(e.currentTarget):window.ORFEUFlow.top(id)},n)));
  const t=h('header.topbar-of',{id:'of-topo'},h('div.of-marca',null,h('img',{src:'/web/orfeu-lira-aprovada.png',alt:'',draggable:false}),'ORFEU'),nav,h('button.of-ajuda',{onclick:()=>{const f=ajudaDaTela[tela()];f?f():document.querySelector('#btn-ajuda').click()}},ico('ajuda',29),'Como usar'),h('div.of-risco'),h('button',{'aria-label':'Configurações',onclick:()=>window.OFConfig.abrir()},ico('engrenagem',34)),janela);
  document.querySelector('.topbar').before(h('div.topbar',{id:'of-topo-caixa'},t));   // a classe topbar permite arrastar a janela
}
function menuFerramentas(alvo){
  const S=window.OFTelas.telas(),v=(id,n)=>S[id]&&{nome:n,acao:()=>window.OFTelas.tecnica(id)};
  menu(alvo,[{nome:'Volume em lote',acao:()=>window.OFLote.ir('volume')},{nome:'Restauração de vinil',acao:()=>window.OFLote.ir('vinil')},{nome:'Os dois juntos, em lote',acao:()=>window.OFLote.ir('lote')},'-',v('qualidade','Qualidade e masterização, painel técnico'),v('video','Karaokê e vídeo'),v('lab','Laboratório'),v('compositor','Compositor, painel completo'),v('versoesR5','Versões, painel completo'),v('voz','Estúdio de voz'),v('clonagem','Clonagem'),'-',v('motores','Motores'),v('orquestrador','Orquestrador'),v('treino','Treinamento'),S.codigo&&v('codigo','Música em código'),'-',v('mineracaoR5','Mineração, painel técnico'),v('revisaoR5','Revisão, painel técnico'),v('bibliotecaTecnica','Biblioteca, painel técnico'),v('biblioteca','Biblioteca antiga')]);
}
const tela=()=>document.body.dataset.of||'';
function aoAbrir(id){document.body.dataset.of=id;const g=window.OFTelas.grupo[id]||GRUPO[id]||id;document.querySelectorAll('#of-topo nav button').forEach(b=>{const on=b.dataset.of===g;b.classList.toggle('on',on);on?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current')})}
/* guia "Como usar" (tela 40) */
function guia(passos){
  passos=passos.filter(p=>document.querySelector(p.alvo));if(!passos.length)return;let i=0;const g=h('div.of-guia',{role:'dialog','aria-label':'Como usar'});document.body.append(g);
  const fim=()=>{g.remove();removeEventListener('keydown',tecla);removeEventListener('resize',ver)},tecla=e=>{if(e.key==='Escape')fim()};addEventListener('keydown',tecla);addEventListener('resize',ver);
  function ver(){const p=passos[i],a=document.querySelector(p.alvo);if(!a){fim();return}a.scrollIntoView({block:'nearest'});const r=a.getBoundingClientRect(),z=escala();
    const b=h('div.balao',null,h('small',null,`Passo ${i+1} de ${passos.length}`,h('button',{'aria-label':'Fechar guia',onclick:fim},ico('x',24,2))),h('h3',null,p.titulo),h('p',null,p.texto),h('div',null,h('u',{role:'button',tabIndex:0,onclick:fim},'Encerrar guia'),h('button.of-b1',{onclick:()=>{if(++i>=passos.length)fim();else ver()}},i+1<passos.length?'Próximo →':'Concluir')));
    g.replaceChildren(h('div.furo',{style:`left:${r.left-4}px;top:${r.top-4}px;width:${r.width+8}px;height:${r.height+8}px`}),b);
    const w=b.getBoundingClientRect();b.style.left=Math.max(10,Math.min(innerWidth-w.width-10,r.right-w.width))/z+'px';b.style.top=(r.bottom+w.height+30>innerHeight?Math.max(10,r.top-w.height-20):r.bottom+18)/z+'px';const seta=h('span.bico',{style:`left:${Math.max(24,Math.min(w.width/z-60,(r.left+r.width/2-b.getBoundingClientRect().left)/z-22))}px`});if(b.getBoundingClientRect().top>r.top)b.prepend(seta);b.querySelector('.of-b1').focus()}
  ver();
}
/* registro das telas novas */
const novas={},grupo={};let S=null,forcar=null;
window.OFTelas={grupo,novas,telas:()=>S||{},
  nova(id,def,{troca,area,ajuda}={}){novas[id]=def;if(area)grupo[id]=area;if(troca)novas[id].troca=troca;if(ajuda)ajudaDaTela[id]=ajuda},
  registrar(s){S=s;s.bibliotecaTecnica={icon:'▣',nome:'Biblioteca, painel técnico',irPara:'bibliotecaR5'};for(const [id,d] of Object.entries(novas))s[id]={icon:'',nome:d.nome,of:true,render:()=>'<div class="of-tela"></div>',init:()=>d.abrir(document.querySelector('#scr-'+id+' .of-tela'))}},
  tecnica(id){forcar=id;window.irPara(id==='bibliotecaTecnica'?'bibliotecaR5':id)},
  destino(id){const f=forcar;forcar=null;if(f)return id;for(const [n,d] of Object.entries(novas))if(d.troca?.includes(id))return n;return id},
  aberta(id){window.OFConfig?.lembrar(id);document.body.classList.toggle('of-ativa',!!S[id]?.of);aoAbrir(id)}};
function iniciar(){document.body.classList.add('of');montarTopo();montarPlayer()}
window.OF={h,ico,icoCoracao,tempo,pedir,outro,onda,arte,capa,menu,avisar,tentar,dialogo,perguntar,marcar,escolherArquivos,barra,barraOnda,botaoTocar,tocarItem,guia,escala,iniciar,pintarPlayer,usarExterno,get externo(){return externo},get atual(){return atual}};
})();
