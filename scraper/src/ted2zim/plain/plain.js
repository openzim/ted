// Plain pages are for readers in which the interface cannot run. Where
// scripts run, they forward to the interface, unless the reader came from the
// interface saying that it does not work: this is what "#plain" tells, and it
// is remembered for the tab.
//
// Written for old browsers on purpose. Whatever fails here leaves the reader
// on a page which works.
;(function () {
  var script = document.currentScript
  if (!script) return
  // one ZIM among others served from the same place: each is told apart
  var KEY = 'ted2zim-plain:' + location.pathname.split('/plain/')[0]
  var plain = location.hash === '#plain'
  try {
    if (plain) sessionStorage.setItem(KEY, '1')
    else plain = sessionStorage.getItem(KEY) === '1'
  } catch (error) {
    // no storage: "#plain" is carried by links, below
  }
  var full = script.getAttribute('data-root') + 'index.html#/' + script.getAttribute('data-route')
  if (!plain) {
    location.replace(full)
    return
  }
  document.addEventListener('DOMContentLoaded', function () {
    var links = document.querySelectorAll('a[href$=".html"]')
    for (var index = 0; index < links.length; index++) {
      links[index].setAttribute('href', links[index].getAttribute('href') + '#plain')
    }
    // the way back to the interface, for when it was only slow to come
    var back = document.querySelector('a.full')
    if (!back) return
    back.setAttribute('href', full)
    back.removeAttribute('hidden')
    back.addEventListener('click', function () {
      try {
        sessionStorage.removeItem(KEY)
      } catch (error) {
        // nothing was remembered
      }
    })
  })
})()
