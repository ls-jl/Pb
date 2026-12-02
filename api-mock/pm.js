import metadata from '../package.json'
export default { getPackageInfo() { return { appid: metadata.appid, version: metadata.version } } }
