local _ = require("gettext")
return {
    name = "buttonlink",
    fullname = _("KOReader Button link"),
    description = _([[Connects a KOReader Button page turner when you turn it on: starts the HTTP server it talks to and lets it find this reader on the local network. Turns itself off when idle, to save battery.]]),
}
