// Private test fixture, excluded from the ZIP. Never accepts an arbitrary URL.
const part = Math.max(1, Math.min(1000, Number(new URL(location.href).searchParams.get('p')) || 1))
document.querySelector('iframe').src = 'https://player.bilibili.com/player.html?isOutside=true&bvid=BV1FR1azREux&p=' + part + '&autoplay=1&muted=1'
