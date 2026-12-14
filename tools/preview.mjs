import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {extname} from 'node:path';

const types = {'.css':'text/css','.html':'text/html','.js':'text/javascript','.jpg':'image/jpeg','.woff2':'font/woff2','.txt':'text/plain; charset=utf-8'};
const files = new Set([
  'index.html', 'Sorting-Machine.html', 'styles.css', 'scene.css', 'scene.js',
  'story.js', 'audio.js', 'textures.js', 'assets/three.min.js', 'assets/THREE-LICENSE.txt',
  'assets/alpine.jpg', 'assets/cosmos.jpg', 'assets/fonts/bodoni-italic.woff2',
  'assets/fonts/bodoni-moda-500.woff2', 'assets/fonts/dm-sans.woff2',
  'assets/fonts/BodoniModa-OFL.txt', 'assets/fonts/DMSans-OFL.txt'
]);
const server = createServer(async (req,res) => {
  const url = new URL(req.url,'http://localhost');
  const file = url.pathname.slice(1) || 'index.html';
  if (!files.has(file)) {
    res.writeHead(404).end(); return;
  }
  try {
    const data = await readFile(new URL('../'+file,import.meta.url));
    res.writeHead(200, {'content-type':types[extname(file)], 'cache-control':'no-store'}).end(data);
  } catch { res.writeHead(404).end(); }
});
server.listen(Number(process.env.PORT || 4186),'127.0.0.1',() => console.log('Preview at http://127.0.0.1:'+server.address().port));
