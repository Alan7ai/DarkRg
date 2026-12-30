'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {rooms,actual,projected}=require('./replay.cjs');
const screen=([x,y])=>[+(70+(y-1600)*.16).toFixed(2),+(96+(8000-x)*.16).toFixed(2)];
const xy=p=>screen(p).join(',');
const [sx,sy]=screen(actual);
const overlays=rooms.BanditCamp.volumes.filter(({volume})=>[6,15,16,20,21].includes(volume)).map(({volume,bounds})=>{
  const [[x1,x2],[y1,y2]]=bounds;
  const [left,top]=screen([x2,y1]);
  return `<rect x="${left}" y="${top}" width="${((y2-y1)*.16).toFixed(2)}" height="${((x2-x1)*.16).toFixed(2)}"><title>BanditCamp A #${volume} · ${JSON.stringify(bounds)}</title></rect>`;
}).join('\n');
const mesh=rooms.BanditCamp.meshes.filter(m=>[1008,1037,1039,1300].includes(m.component)).map(m=>{
  const [x,y]=screen(m.center);
  return `<path d="M${x} ${y-6}l6 6 -6 6 -6 -6Z" fill="#754eaf"><title>${m.mesh} #${m.component} · ${m.center}</title></path>`;
}).join('\n');
const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="715" viewBox="0 0 1000 715" role="img" aria-labelledby="title desc">
<title id="title">废墟第一行第四列的吊桥阻挡</title>
<desc id="desc">玩家在狼群营地东北部出生。西邻强盗营地的两道吊桥侧墙朝东伸入，沿正南推算约五点七米触及第一道墙。</desc>
<defs><pattern id="grid" width="64" height="64" patternUnits="userSpaceOnUse" x="70" y="96"><path d="M64 0H0V64" fill="none" stroke="#dbe2e7" stroke-width="1.5"/></pattern></defs>
<rect width="1000" height="715" fill="#fafbfc"/>
<g font-family="Microsoft YaHei, PingFang SC, sans-serif" fill="#192b40">
<text x="70" y="43" font-weight="bold" font-size="25">狼群营地 · 西侧吊桥伸入出生区</text>
<text x="70" y="70" fill="#55697b" font-size="15">3745　第一行第四列　·　20261219-193306227　·　世界坐标，单位厘米</text>
<rect x="70" y="96" width="512" height="512" fill="url(#grid)" stroke="#56677a" stroke-width="2"/>
<path d="M70 305H514V399H70" fill="#f1dabb" opacity=".55"/>
<g fill="#cf5139" stroke="#aa3927" stroke-width="1">${overlays}</g>
<g font-size="15" fill="#fff" font-weight="bold"><text x="270" y="278">#20</text><text x="270" y="425">#21</text></g>
${mesh}
<path d="M${xy(actual)}L${xy(projected.towardSouth.intersection)}M${xy(actual)}L${xy(projected.alongStartYaw.intersection)}" stroke="#006e69" stroke-width="3" stroke-dasharray="6 4" fill="none"/>
<circle cx="${sx}" cy="${sy}" r="8" fill="#006e69" stroke="#fff" stroke-width="2"/>
<circle cx="${sx}" cy="${screen(projected.towardSouth.intersection)[1]}" r="5" fill="#fff" stroke="#006e69" stroke-width="2"/>
<g font-size="15"><text x="86" y="124">北 ↑　+X</text><text x="86" y="148" fill="#55697b">西邻为强盗营地</text>
<text x="425" y="171" fill="#006e69">实测出生点</text><text x="421" y="231" fill="#006e69">约 5.69 米</text>
<text x="269" y="356" fill="#764f22">吊桥向东伸入 →</text>
<text x="321" y="574" fill="#55697b">南邻为广场</text></g>
<path d="M185 608h26M441 608h26M582 211v26M582 467v26" stroke="#2694b3" stroke-width="8"/>
<text x="70" y="641" font-size="15">南 ↓　−X</text><text x="505" y="641" font-size="15">东 →　+Y</text>
<g transform="translate(622 114)">
<text font-size="20" font-weight="bold">已记录</text>
<circle cx="7" cy="37" r="6" fill="#006e69"/><text x="24" y="43" font-size="17">第 5.019 秒的玩家位置</text>
<text x="24" y="70" fill="#55697b" font-size="16">X 7564　Y 4411　Z 95.4</text>
<text y="120" font-size="20" font-weight="bold">按本局几何还原</text>
<rect x="0" y="146" width="14" height="14" fill="#cf5139"/>
<text x="24" y="159" font-size="16">强盗营地的五处主要阻挡体</text>
<text x="24" y="187" font-size="15" fill="#55697b">#20 高度范围 −153 至 633</text>
<path d="M7 213l7 7 -7 7 -7 -7Z" fill="#754eaf"/>
<text x="24" y="226" font-size="16">吊桥、门、地板和岩石网格原点</text>
<path d="M0 259H14" stroke="#2694b3" stroke-width="7"/>
<text x="24" y="265" font-size="16">计划中相互配对的门点</text>
<text y="318" font-size="20" font-weight="bold">两条假设路线</text>
<text y="355" font-size="16">正南直行约 5.69 米触及 #20。</text>
<text y="385" font-size="16">沿出生朝向直行约 5.89 米也会</text>
<text y="412" font-size="16">与同一个阻挡体相交。</text>
<text y="460" font-size="15" fill="#55697b">虚线为几何推算。未记录玩家移动</text>
<text y="486" font-size="15" fill="#55697b">轨迹、碰撞对象或当时的画面。</text>
</g>
<path d="M70 672H134M70 667v10M134 667v10" stroke="#192b40" stroke-width="2"/><text x="145" y="677" font-size="14">4 米</text>
</g></svg>`;
fs.writeFileSync(path.join(__dirname,'route.svg'),svg+'\n');
