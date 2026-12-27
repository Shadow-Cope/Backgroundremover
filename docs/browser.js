let sessionPromise;
async function getSession(report) {
  if (!sessionPromise) {
    sessionPromise = (async () => {
      report('Loading browser runtime…');
      const ort = await import('https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/ort.wasm.min.mjs');
      ort.env.wasm.numThreads = 1;
      ort.env.wasm.wasmPaths = 'https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/';
      const manifestResponse = await fetch('./model/manifest.json');
      if (!manifestResponse.ok) throw new Error('Could not load model manifest.');
      const parts = await manifestResponse.json();
      const model = new Uint8Array(parts.reduce((sum, p) => sum + p.size, 0));
      let downloaded = 0;
      const offsets = [];
      let cursor = 0;
      for (const part of parts) { offsets.push(cursor); cursor += part.size; }
      for (let start=0; start<parts.length; start+=4) {
        await Promise.all(parts.slice(start,start+4).map(async (part,j) => {
          const response = await fetch('./model/' + part.name);
          if (!response.ok) throw new Error('Could not download the AI model.');
          const bytes = new Uint8Array(await response.arrayBuffer());
          if (bytes.length !== part.size) throw new Error('Incomplete model download.');
          model.set(bytes, offsets[start+j]);
          downloaded += bytes.length;
          report('Downloading AI model� ' + Math.round(downloaded / model.length * 100) + '%');
        }));
      }
      report('Starting AI model…');
      const session = await ort.InferenceSession.create(model, {executionProviders: ['wasm']});
      return {ort, session};
    })().catch(error => { sessionPromise = null; throw error; });
  }
  return sessionPromise;
}
function canvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return c;
}
window.removeInBrowser = async (file, settings, report) => {
  const bitmap = await createImageBitmap(file);
  try {
    if (bitmap.width * bitmap.height > 40000000) throw new Error('Image exceeds 40 megapixels.');
    const {ort, session} = await getSession(report);
    report('Removing background…');
    const input = canvas(1024, 1024);
    const ctx = input.getContext('2d', {willReadFrequently:true});
    ctx.drawImage(bitmap, 0, 0, 1024, 1024);
    const pixels = ctx.getImageData(0, 0, 1024, 1024).data;
    const count = 1024 * 1024;
    const tensor = new Float32Array(count * 3);
    const mean = [0.485,0.456,0.406], std = [0.229,0.224,0.225];
    let peak = 1;
    for (let i=0;i<count;i++) peak = Math.max(peak,pixels[i*4],pixels[i*4+1],pixels[i*4+2]);
    for (let i=0;i<count;i++) for (let c=0;c<3;c++)
      tensor[c*count+i] = (pixels[i*4+c]/peak-mean[c])/std[c];
    const outputs = await session.run({[session.inputNames[0]]:new ort.Tensor('float32',tensor,[1,3,1024,1024])});
    const raw = outputs[session.outputNames[0]].data;
    let min=Infinity, max=-Infinity;
    const mask = new Float32Array(count);
    for (let i=0;i<count;i++) {
      mask[i] = 1/(1+Math.exp(-raw[i]));
      min=Math.min(min,mask[i]); max=Math.max(max,mask[i]);
    }
    const maskCanvas=canvas(1024,1024), mc=maskCanvas.getContext('2d');
    const md=mc.createImageData(1024,1024);
    const half=0.04+0.44*settings.softness/100;
    for (let i=0;i<count;i++) {
      let a=(mask[i]-min)/Math.max(max-min,1e-8);
      let t=Math.max(0,Math.min(1,(a-(0.5-half))/(2*half)));
      let v=Math.round(255*t*t*(3-2*t));
      md.data.set([v,v,v,255],i*4);
    }
    mc.putImageData(md,0,0);
    const full=canvas(bitmap.width,bitmap.height), fc=full.getContext('2d',{willReadFrequently:true});
    fc.drawImage(maskCanvas,0,0,full.width,full.height);
    const alpha=fc.getImageData(0,0,full.width,full.height).data;
    fc.clearRect(0,0,full.width,full.height);
    fc.drawImage(bitmap,0,0);
    const image=fc.getImageData(0,0,full.width,full.height);
    for (let i=0;i<image.data.length;i+=4) image.data[i+3]=Math.round(image.data[i+3]*alpha[i]/255);
    fc.putImageData(image,0,0);
    return await new Promise((resolve,reject) => full.toBlob(blob => blob ? resolve(blob) : reject(new Error('PNG creation failed.')),'image/png'));
  } finally { bitmap.close(); }
};
