// Falcon web preview only; build_miniapp.py never copies api-mock into an AMR.
import metadata from '../package.json'
export const browserPlayer = {
  getSystemDisplayConfig() { return JSON.stringify({ width: window.innerWidth, height: window.innerHeight }) },
  updateInstall() { return Promise.resolve({ stage: 'idle', current: metadata.version, reopen: false }) },
  startBrowser() { throw new Error('The web preview cannot start the native browser') },
}
