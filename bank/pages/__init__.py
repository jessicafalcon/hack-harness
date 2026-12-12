"""One module per page. bank/web.py loads every module in this folder; a module registers its routes with
`@page(...)` from bank.web. A page asks the door (req.app.door) and nothing else for anything on an account."""
