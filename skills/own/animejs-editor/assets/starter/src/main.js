import { animate, createTimeline, stagger } from 'animejs';

// 起手页只做一件事：把“可被编辑器编辑”的写法摆出来。
// 规则：每次注册都有 literal id；值写成字面量或可编辑工厂；时间轴结尾调 init()。

animate('.hero-sub', {
  id: 'Sub fade',
  opacity: { from: 0, to: 1 },
  y: { from: 12, to: 0 },
  duration: 700,
  delay: 200,
  ease: 'out(3)',
});

const intro = createTimeline({ id: 'Hero intro' });

intro.add('.hero-title', {
  id: 'Title reveal',
  opacity: { from: 0, to: 1 },
  y: { from: 24, to: 0 },
  duration: 400,
  ease: 'out(3)',
}, 0);

intro.label('Cards in', '+=100');

intro.add('.hero-card', {
  id: 'Cards rise',
  opacity: { from: 0, to: 1 },
  y: { from: 60, to: 0 },
  duration: 600,
  ease: 'out(3)',
}, stagger(100, { start: 'Cards in' }));

intro.label('Ready');

intro.add('.hero-footer', {
  id: 'Footer reveal',
  opacity: { from: 0, to: 1 },
  duration: 200,
}, 'Ready');

intro.init();