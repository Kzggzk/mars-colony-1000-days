// Work only on the local encoder's own movie. With moov after mdat, extending
// the index cannot shift sample offsets. No external file is accepted here.
const four=bytes=>String.fromCharCode(...bytes)
function children(buf,start=0,end=buf.byteLength){
 const dv=new DataView(buf),arr=[]
 for(let i=start;i+8<=end;){
  let size=dv.getUint32(i)
  if(size===1)size=Number(dv.getBigUint64(i+8))
  if(size<8||i+size>end)throw Error('Invalid encoded atom size')
  arr.push({at:i,size,tag:four(new Uint8Array(buf,i+4,4)),start:i+8,end:i+size})
  i+=size
 }
 return arr
}
// Search on the actual sample pairs. No global AAC delay is assumed.
export function measureLag(input,output){
 const limit=Math.min(5500,output.length-200),n=Math.min(input.length,output.length),step=Math.max(1,Math.floor(n/3120))
 let best=-2,lag=0
 for(let d=0;d<=limit;d++){
  let xy=0,xx=0,yy=0
  const end=Math.min(n,output.length-d)
  for(let i=0;i<end;i+=step){
   const x=input[i],y=output[i+d]
   xy+=x*y;xx+=x*x;yy+=y*y
  }
  const corr=xy/Math.max(1e-22,Math.sqrt(xx*yy))
  if(corr>best){best=corr;lag=d}
 }
 return {lag,correlation:best}
}
export function trimMovie(buffer,sampleRate,offset,length){
 const mv=children(buffer),moov=mv.find(b=>b.tag==='moov'),mdat=mv.find(b=>b.tag==='mdat')
 if(!moov||!mdat||moov.at<mdat.end)throw Error('Unrecognized MP4 layout')
 const descend=b=>children(buffer,b.start,b.end),inside=(a,k)=>descend(a).find(b=>b.tag===k)
 const mvhd=inside(moov,'mvhd'),tracks=descend(moov).filter(t=>t.tag==='trak')
 const audio=tracks.find(t=>four(new Uint8Array(buffer,inside(inside(t,'mdia'),'hdlr').at+16,4))==='soun')
 const tkhd=inside(audio,'tkhd'),mdhd=inside(inside(audio,'mdia'),'mdhd')
 if(inside(audio,'edts'))throw Error('Pre-edited media is not an export target')
 const view=new DataView(buffer)
 for(const h of [tkhd,mdhd,mvhd])if(view.getUint8(h.start)!==0)throw Error('Expected 32-bit time fields')
 if(view.getUint32(mdhd.at+20)!==sampleRate)throw Error('Inconsistent audio clock')
 const dur=Math.round(length*view.getUint32(mvhd.at+20)/sampleRate)
 // Single 1:1 edit. Duration is in movie units, offset in audio samples.
 const bytes=new Uint8Array(36),dv=new DataView(bytes.buffer)
 const code=(i,t)=>bytes.set([...t].map(c=>c.charCodeAt(0)),i)
 dv.setUint32(0,36);code(4,'edts');dv.setUint32(8,28);code(12,'elst')
 dv.setUint32(20,1);dv.setUint32(24,dur);dv.setInt32(28,offset);dv.setUint16(32,1)
 view.setUint32(mvhd.at+24,dur);view.setUint32(tkhd.at+28,dur)
 for(const box of [audio,moov])view.setUint32(box.at,box.size+bytes.length)
 return [new Uint8Array(buffer,0,tkhd.end),bytes,new Uint8Array(buffer,tkhd.end)]
}
