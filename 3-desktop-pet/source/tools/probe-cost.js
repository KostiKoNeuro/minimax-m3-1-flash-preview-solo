// Cost probe: generate ONE tiny test image and report credits consumed.
const k = require('./kie');
const path = require('path');

(async () => {
  const before = await k.credits();
  console.log('credits before:', before);
  const taskId = await k.createTask('gpt-image-2-5-flare-text-to-image', {
    prompt: 'a single small orange dot on white background, minimal test image',
    aspect_ratio: '1:1',
    resolution: '1K',
    background: 'transparent',
  });
  console.log('taskId', taskId);
  const d = await k.poll(taskId, (s) => console.log('state', s.state));
  const urls = JSON.parse(d.resultJson).resultUrls;
  await k.download(urls[0], path.join(__dirname, '..', 'build', 'probe.png'));
  const after = await k.credits();
  console.log('creditsConsumed field:', d.creditsConsumed);
  console.log('credits after:', after);
  console.log('delta:', after - before);
  console.log('url', urls[0]);
})();