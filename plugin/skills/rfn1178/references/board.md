# The page, published

The script makes the page; publishing it belongs to the assistant, with the tool of the session. It calls no other site, and shows everything as plain text.

**Give it both capabilities** when it is first published, or right after when the tool declares them apart, or the person will have to copy their opinions and will not be able to export:

```json
{"downloads": {}, "db": {"rules": [{"path": "opinions", "read": "admin", "write": "admin"}]}}
```

- `db`: the page saves each click in the collection `opinions`, readable and writable by its editors only. It cannot wake the conversation: the person writes a word when done. Until the database answers, or without one, the browser keeps the opinions and the page offers a text to copy.
- `downloads`: the tree as a picture, the whole search as a PDF.

**In a cloud session**, the tool that publishes may refuse a file outside the folders of the session: copy the page into its scratch folder first, and publish the copy.

**Keep its address** as soon as it is published: `board --url ADDRESS`. It travels with the search from then on.

**Read the opinions**: save the whole collection `opinions` as a file (`db_list` with `as_file` and `limit` 1000, or the like), then `answers FILE` on that very file. Opinions already known are skipped, the latest one wins.

**Publish again at the same address**, once a wave: the opinions stay in the database, and the page keeps the latest of the two. Whoever is reading finds the same card at the same place. From another tab, a sign on “to judge” says how many names have come, until that tab is opened. When that list is already open and scrolled, a button over it counts those that came above, down to none as one scrolls up to them; a click goes to the top.

**The tree** comes in two shapes, switched in its corner. *Pruned*: a name that is liked has a card; one that is out of the running but led to a name still in it is only outlined, in dashes; a name to judge is one word; the others are a count (“23 no”) that opens with a click. When the frame is short, each maybe is tightened first. *Full*: a card for each name still in the running, or that led to one; the others are a count there too, in a dashed box. The pruned tree is set from the top; in the full one, each name faces the middle of what it gave. The page remembers the shape.

Both follow the same rules. **Order**: the branch that holds the best comes first. **Folding**: a branch without anything in the running is closed, or joins the count; when the frame is too short, those that only hold maybes close too, the ones without news for longest first. A branch that hides a yes or a name of the latest wave is never closed by the page; names left without an opinion in earlier waves are a count. **When it changes**: a name judged keeps its place and takes the colour of its opinion; its family is arranged again once its last name is judged and let go, the whole tree when no name is left to judge, when new names come, by “Tidy up and see it all”, or when the shape or the width changes. A branch closed by hand stays so until new names come in it. A comment follows the same rule: written since then, it takes its line in the tree at the next arrangement, and the card holds it meanwhile. A box or a branch closed again gives back the view it had moved, unless the reader has moved the tree since.

**A name turned down that a trade mark rules out too** says so on its card, and offers “Bring back” rather than a yes that `answers` would refuse.

**In another session**, without copying anything by hand:

1. No search file here: list the published pages and find the one of this project (its title begins with "In search of a name" or "Recherche de nom").
2. Save its `index.html` as a file (`read_file` with `paths`, or the like), rather than reading it into the conversation: the search inside is compressed.
3. `resume THAT-FILE --url ADDRESS`: names, opinions and general notes come back.
4. Read the opinions as above: the page holds only those known when it was last published.

A page kept in the person's folder is taken up the same way, from step 3, without the address.

**Another language**: the texts of the page are in `scripts/board-text.json`, one block for each language. English is used when the person's has none.
