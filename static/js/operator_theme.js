/** Sync Trato Operator standalone pages with LNbits dark-mode preference. */
(function () {
  function readLnbitsDark() {
    try {
      var raw = localStorage.getItem('lnbits.darkMode')
      if (raw === null || raw === 'null' || raw === 'undefined') return null
      if (raw === 'true') return true
      if (raw === 'false') return false
      try {
        var parsed = JSON.parse(raw)
        if (typeof parsed === 'boolean') return parsed
      } catch (_e) {
        /* ignore */
      }
      return null
    } catch (_err) {
      return null
    }
  }

  function prefersDark() {
    try {
      return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
    } catch (_e) {
      return false
    }
  }

  var stored = readLnbitsDark()
  var dark = stored !== null ? stored : prefersDark()
  window.__TRATO_OP_DARK__ = dark

  function apply() {
    document.body.classList.toggle('body--dark', dark)
    document.body.classList.toggle('body--light', !dark)
  }

  if (document.body) apply()
  else document.addEventListener('DOMContentLoaded', apply)
})()
