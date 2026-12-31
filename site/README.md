# Website source

Edit `source.html`, then run `python tools/build_site.py` from the repository root. The command writes the identical canonical `index.html` and compatibility `indexupdatedsrmachine3.html` pages. Run `python tools/build_site.py --check` in CI or before committing.

The page includes embedded images, fonts, scripts and their license text. Keep these embedded resources and notices together when editing. The two public URLs and their installer targets must remain equivalent.
