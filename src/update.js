'use strict';
// In-app updates from the GitHub releases, through electron-updater (MIT). Nothing downloads until the user presses Update.
function createUpdater({ updater, current, busy = () => false, onState = () => {} }) {
  let state = { status: 'idle', current, version: '', percent: 0, message: '' };
  const set = (patch) => { state = { ...state, message: '', ...patch }; onState(state); return state; };
  const fail = (err) => set({ status: 'error', message: /read-only volume/i.test(String(err && err.message))
    ? 'Move myPod into your Applications folder, open it from there, then update.'
    : 'Could not update. Check your internet connection and try again.' });
  if (updater) {
    updater.autoDownload = false;
    updater.on('update-available', (info) => set({ status: 'available', version: info.version }));
    updater.on('update-not-available', () => set({ status: 'none' }));
    updater.on('download-progress', (p) => set({ status: 'downloading', percent: Math.round(p.percent) }));
    updater.on('update-downloaded', () => {
      if (busy()) return set({ status: 'available', message: 'Downloaded. Press Update again when the current download or send has finished.' });
      set({ status: 'installing' });
      updater.quitAndInstall();
    });
    updater.on('error', fail);
  }
  const working = () => ['checking', 'downloading', 'installing'].includes(state.status);
  return {
    state: () => state,
    async check() {
      if (!updater) return set({ status: 'error', message: 'Updates only work in the installed app.' });
      if (working()) return state;
      set({ status: 'checking' });
      try { await updater.checkForUpdates(); } catch (e) { fail(e); }
      return state;
    },
    async install() {
      if (!updater || working() || !state.version) return state;
      if (busy()) return set({ status: 'available', message: 'Wait for the current download or send to finish.' });
      set({ status: 'downloading', percent: 0 });
      try { await updater.downloadUpdate(); } catch (e) { fail(e); }
      return state;
    },
  };
}

module.exports = { createUpdater };
