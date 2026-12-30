// Screens compared before and after a pull request (shared workflow before-after.yml): the board with the made-up search of
// tests/test_page.py.
export default {
  title: 'RFN1178, the choice page',
  paths: ['plugin/skills/rfn1178/scripts/board.html', 'plugin/skills/rfn1178/scripts/board.css', 'plugin/skills/rfn1178/scripts/board.js', 'plugin/skills/rfn1178/scripts/board.py', 'plugin/skills/rfn1178/scripts/board-text.json', 'plugin/skills/rfn1178/scripts/export.js', 'plugin/skills/rfn1178/scripts/wording.py', 'plugin/skills/rfn1178/scripts/literata.woff2'],
  prepare: 'python3 tests/before_after_board.py before-after-page',
  root: 'before-after-page',
  time: '2026-12-29T09:00:00Z',
  views: [
    { name: 'Board', url: '' },
    { name: 'To judge', url: '?new', steps: (page) => page.locator('.tabs .s-new').click() },
  ],
};
