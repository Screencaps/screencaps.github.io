/* UI18 local QR encoder: QR Model 2, byte mode, error correction L, mask 0.
 * Version 4 (80 data codewords) or 10 (274), ISO/IEC 18004 placement. */
(function(root){
'use strict';
function qr(text){
 const bytes=new TextEncoder().encode(text),v=bytes.length<=78?4:10;
 if(bytes.length>271)throw Error('QR: address too long');
 const blocks=v===4?[80]:[68,68,69,69],ecc=v===4?20:18,cap=blocks.reduce((a,b)=>a+b,0),bits=[];
 const put=(n,k)=>{for(let i=k-1;i>=0;i--)bits.push((n>>>i)&1)};
 put(4,4);put(bytes.length,v<10?8:16);for(const b of bytes)put(b,8);
 put(0,Math.min(4,cap*8-bits.length));while(bits.length%8)bits.push(0);
 const data=[];for(let i=0;i<bits.length;i+=8)data.push(bits.slice(i,i+8).reduce((a,b)=>a*2+b,0));
 for(let i=0;data.length<cap;i++)data.push(i%2?17:236);
 const mul=(x,y)=>{let z=0;while(y){if(y&1)z^=x;y>>>=1;x<<=1;if(x&256)x^=285}return z};
 let gen=[1],a=1;for(let i=0;i<ecc;i++){const next=Array(gen.length+1).fill(0);gen.forEach((g,j)=>{next[j]^=g;next[j+1]^=mul(g,a)});gen=next;a=mul(a,2)}
 let offset=0;const chunks=blocks.map(n=>{const d=data.slice(offset,offset+n);offset+=n;return d});
 const checks=chunks.map(d=>{const r=d.concat(Array(ecc).fill(0));for(let i=0;i<d.length;i++){const f=r[i];for(let j=0;j<gen.length;j++)r[i+j]^=mul(gen[j],f)}return r.slice(d.length)});
 const code=[];for(let i=0;i<Math.max(...blocks);i++)for(const d of chunks)if(i<d.length)code.push(d[i]);for(let i=0;i<ecc;i++)for(const d of checks)code.push(d[i]);
 const n=17+4*v,m=Array.from({length:n},()=>Array(n).fill(null));
 const set=(x,y,c)=>{if(x>=0&&y>=0&&x<n&&y<n)m[y][x]=c?1:0};
 function finder(x,y){for(let dy=-4;dy<=4;dy++)for(let dx=-4;dx<=4;dx++){const d=Math.max(Math.abs(dx),Math.abs(dy));set(x+dx,y+dy,d!==2&&d!==4)}}
 finder(3,3);finder(n-4,3);finder(3,n-4);
 const positions=v===4?[6,26]:[6,28,50];
 for(const y of positions)for(const x of positions){if((x===6&&y===6)||(x===6&&y===n-7)||(x===n-7&&y===6))continue;for(let dy=-2;dy<=2;dy++)for(let dx=-2;dx<=2;dx++)set(x+dx,y+dy,Math.max(Math.abs(dx),Math.abs(dy))!==1)}
 for(let i=8;i<n-8;i++){if(m[6][i]===null)set(i,6,i%2===0);if(m[i][6]===null)set(6,i,i%2===0)}
 const bch=(value,shift,poly)=>{let x=value<<shift;for(let i=31-Math.clz32(x);i>=shift;i--)if((x>>>i)&1)x^=poly<<(i-shift);return (value<<shift)|x};
 const fmt=bch(8,10,0x537)^0x5412,bit=(x,i)=>(x>>>i)&1;
 for(let i=0;i<=5;i++)set(8,i,bit(fmt,i));set(8,7,bit(fmt,6));set(8,8,bit(fmt,7));set(7,8,bit(fmt,8));for(let i=9;i<15;i++)set(14-i,8,bit(fmt,i));
 for(let i=0;i<8;i++)set(n-1-i,8,bit(fmt,i));for(let i=8;i<15;i++)set(8,n-15+i,bit(fmt,i));set(8,n-8,1);
 if(v>=7){const ver=bch(v,12,0x1f25);for(let i=0;i<18;i++){const x=n-11+i%3,y=Math.floor(i/3);set(x,y,bit(ver,i));set(y,x,bit(ver,i))}}
 let k=0,up=true;for(let right=n-1;right>=1;right-=2){if(right===6)right--;for(let j=0;j<n;j++){const y=up?n-1-j:j;for(let x=right;x>=right-1;x--){if(m[y][x]!==null)continue;const b=k<code.length*8?bit(code[k>>>3],7-k%8):0;set(x,y,b^((x+y)%2===0));k++}}up=!up}
 if(k<code.length*8||m.some(r=>r.includes(null)))throw Error('QR placement failure');return m;
}
root.scQrMatrix=qr;
})(typeof window==='undefined'?globalThis:window);
