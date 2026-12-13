// Dev-time sprite generation for "Byte" the desktop hamster.
// Generates ONE reference sheet, then every pose as an image-to-image edit of it.
// Output: assets/sprites/*.png  (raw downloads kept in build/raw for inspection)

const fs = require('fs');
const path = require('path');
const k = require('./kie');

const ROOT = path.join(__dirname, '..');
const RAW = path.join(ROOT, 'build', 'raw');
fs.mkdirSync(RAW, { recursive: true });

// ---------------------------------------------------------------- character
// One fixed description, reused in every prompt so the model keeps the look.
const CHARACTER = [
  'a cute chubby cartoon HAMSTER standing on all fours,',
  'warm golden-caramel fur (light tan #E0A860) with a soft cream belly patch (#F7E7C9),',
  'huge round nerd glasses with thin dark-grey metal rims and bright round lenses,',
  'big friendly dark eyes visible through the glasses, small pink nose, tiny whiskers,',
  'stubby short legs, small round ears, tiny curled tail',
].join(' ');

const STYLE = [
  'clean flat vector cartoon sticker style, bold smooth dark-brown outlines,',
  'soft cel shading, bright cheerful palette, kawaii proportions, big head,',
  'single character only, centered, full body entirely inside the frame,',
  'plain fully transparent background, no shadow, no ground, no text, no props unless stated',
].join(', ');

const RIGHT = 'side three-quarter view, body and FACE oriented to the RIGHT (toward the right edge of the image)';

const MASTER_PROMPT =
  `${CHARACTER}. ${RIGHT}, neutral relaxed standing pose, looking forward. ${STYLE}.`;

// ---------------------------------------------------------------- pose list
// name -> prompt fragment describing the pose (full body, facing right)
const POSES = {
  idle: 'standing still, relaxed neutral pose, all four paws on the ground, calm friendly half-smile, tail visible',

  walk1: 'mid stride walking to the right, front right paw lifted forward and rear left paw lifted back, legs clearly in motion, body leaning slightly forward',
  walk2: 'walking to the right, front paws planted on the ground directly under the chest, rear paws extended backwards, mid-stride',
  walk3: 'mid stride walking to the right, front right paw lifted forward and rear left paw lifted back again but with the body slightly lower, opposite bounce of the body',
  walk4: 'walking to the right, about to plant the front paws, rear paw pushing off the ground, body slightly higher',

  sleep: 'curled up asleep in a tight round ball, eyes closed behind the glasses, tiny ' + '"zzz"' + ' bubble omitted, cheeks puffed, tail wrapped around the nose',

  drag: 'held up by the scruff of the neck, dangling in the air, all four legs hanging straight down and limp, body stretched vertically, tiny paws dangling, surprised wide eyes',

  fall: 'falling through the air, body tilted, all four legs splayed out in panic, arms and legs spread wide, startled expression, motion implied',

  happy: 'jumping for joy in place, both front paws thrown up in the air celebrating, eyes closed in a huge happy squint, mouth open in a big smile, extremely enthusiastic',

  read: 'sitting upright on its hind legs holding a small white rectangular sheet of paper in both front paws and reading it, eyes looking down at the paper, glasses slightly low on the nose',

  eat: 'sitting upright holding a single black-and-white striped sunflower seed in both front paws and nibbling it, cheeks full, tiny happy squinting eyes, mouth on the seed',
};

const AR = '1:1';

// kie.ai has no working public "upload local file" endpoint, but a generated
// image's own resultUrl IS public, so we reuse the master image as reference.
async function gen(model, input, outName) {
  const dest = path.join(RAW, outName + '.png');
  const urlFile = dest + '.url';
  if (fs.existsSync(dest) && fs.existsSync(urlFile) && fs.statSync(dest).size > 2000) {
    console.log('  skip (cached)', outName);
    return fs.readFileSync(urlFile, 'utf8').trim();
  }
  const taskId = await k.createTask(model, input);
  const d = await k.poll(taskId);
  const urls = JSON.parse(d.resultJson).resultUrls;
  await k.download(urls[0], dest);
  fs.writeFileSync(urlFile, urls[0]);
  console.log(`  ok ${outName}  (${d.creditsConsumed} cr)`);
  return urls[0];
}

(async () => {
  const before = await k.credits();
  console.log('credits before:', before);

  const only = process.argv.slice(2);

  // 1. master reference (text to image)
  let refUrl;
  if (!only.length || only.includes('master')) {
    console.log('generating master reference...');
    refUrl = await gen('gpt-image-2-5-flare-text-to-image',
      { prompt: MASTER_PROMPT, aspect_ratio: AR, resolution: '1K', background: 'transparent' },
      'master');
  } else {
    refUrl = fs.readFileSync(path.join(RAW, 'master.png.url'), 'utf8').trim();
  }
  console.log('reference url ok');

  // 2. every pose as an edit of the reference
  const names = only.length ? only : Object.keys(POSES);
  for (const name of names) {
    if (name === 'master' || !POSES[name]) continue;
    console.log('generating', name, '...');
    const prompt =
      `${CHARACTER}. ${RIGHT}. POSE: ${POSES[name]}. ` +
      `Keep exactly the same character design, fur colors, glasses, proportions and art style as the reference image. ${STYLE}.`;
    await gen('gpt-image-2-5-flare-image-to-image',
      { prompt, input_urls: [refUrl], aspect_ratio: AR, resolution: '1K', background: 'transparent' },
      name);
  }

  const after = await k.credits();
  console.log('credits after:', after, ' spent:', (before - after).toFixed(2),
    ' ~USD $' + ((before - after) * 0.005).toFixed(3));
})();
