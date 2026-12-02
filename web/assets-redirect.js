'use strict';
const [asset, tab] = location.hash.slice(1).split('/');
const params = new URLSearchParams();
try {
  if (asset) params.set('equipment', decodeURIComponent(asset));
  if (tab) params.set('tab', decodeURIComponent(tab));
} catch { params.delete('equipment'); params.delete('tab'); }
location.replace('/#/studio' + (params.size ? '?' + params : ''));
