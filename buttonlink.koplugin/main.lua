--[[
Answers KOReader Button page turners looking for this reader.

The button broadcasts "KOREADER-BUTTON?" over UDP. This plugin starts the
HTTP server (the built-in HTTP inspector plugin) if it isn't running, then
replies "KOREADER-HERE <http port> <device model>" to the sender, so the
button learns the reader's address even after the IP changes.
--]]

local Device = require("device")
local UIManager = require("ui/uimanager")
local WidgetContainer = require("ui/widget/container/widgetcontainer")
local logger = require("logger")
local socket = require("socket")
local _ = require("gettext")
local T = require("ffi/util").template

local DISCOVERY_PORT = 18080
local QUERY = "KOREADER-BUTTON?"
local REPLY = "KOREADER-HERE"

local settings = G_reader_settings:readSetting("buttonlink", { enabled = true })

-- The plugin is instantiated again on every document load and reader/file
-- manager switch, so the socket lives here, owned by the newest instance.
local listener = {
    udp = nil,
    owner = nil,
}

-- Kindles drop incoming packets unless a port is opened. Deleting first keeps
-- this from piling up duplicate rules if KOReader ever crashed with them in.
local function firewall(open)
    if not Device:isKindle() then return end
    local rules = {
        string.format("INPUT -p udp --dport %d -j ACCEPT", DISCOVERY_PORT),
        string.format("OUTPUT -p udp --sport %d -j ACCEPT", DISCOVERY_PORT),
    }
    for _, rule in ipairs(rules) do
        os.execute("iptables -D " .. rule .. " 2>/dev/null")
        if open then
            os.execute("iptables -A " .. rule)
        end
    end
end

function listener:start()
    if self.udp then return true end
    local udp, err = socket.udp()
    if not udp then return false, err end
    local ok
    ok, err = udp:setsockname("*", DISCOVERY_PORT)
    if not ok then
        udp:close()
        return false, err
    end
    udp:settimeout(0)
    self.udp = udp
    firewall(true)
    UIManager:insertZMQ(self)
    logger.dbg("ButtonLink: listening on UDP port", DISCOVERY_PORT)
    return true
end

function listener:stop()
    if not self.udp then return end
    UIManager:removeZMQ(self)
    self.udp:close()
    self.udp = nil
    firewall(false)
    logger.dbg("ButtonLink: stopped listening")
end

-- UIManager calls this as an iterator on every loop turn; it yields no input
-- events, so it handles whatever datagrams are waiting and returns nil.
function listener:waitEvent()
    while self.udp do
        local data, ip, port = self.udp:receivefrom()
        if not data then return end
        if data:sub(1, #QUERY) == QUERY and self.owner then
            local http_port = self.owner:ensureHttpServer()
            if http_port then
                local reply = string.format("%s %d %s", REPLY, http_port, Device.model or "KOReader")
                self.udp:sendto(reply, ip, port)
                logger.dbg("ButtonLink: answered", ip, port)
            end
        end
    end
end

local ButtonLink = WidgetContainer:extend{
    name = "buttonlink",
}

function ButtonLink:init()
    listener.owner = self
    if settings.enabled then
        self:startListening(false)
    end
    self.ui.menu:registerToMainMenu(self)
end

function ButtonLink:startListening(interactive)
    local ok, err = listener:start()
    if ok then return end
    logger.warn("ButtonLink: cannot listen on UDP port", DISCOVERY_PORT, err)
    if interactive then
        local InfoMessage = require("ui/widget/infomessage")
        UIManager:show(InfoMessage:new{
            text = T(_("KOReader Button: cannot listen on UDP port %1.\n\n%2"), DISCOVERY_PORT, tostring(err)),
        })
    end
end

-- Returns the HTTP server's port, starting the server first if needed.
function ButtonLink:ensureHttpServer()
    local inspector = self.ui and self.ui.httpinspector
    if not inspector then
        logger.warn("ButtonLink: the HTTP inspector plugin is disabled")
        return
    end
    if not inspector:isRunning() then
        inspector:start()
        if not inspector:isRunning() then return end
    end
    local http_settings = G_reader_settings:readSetting("httpinspector")
    return http_settings and http_settings.port or 8080
end

function ButtonLink:resumeListening()
    if settings.enabled and listener.owner == self then
        self:startListening(false)
    end
end

function ButtonLink:onCloseWidget()
    if listener.owner == self then
        listener:stop()
        listener.owner = nil
    end
end

function ButtonLink:onSuspend() listener:stop() end
function ButtonLink:onEnterStandby() listener:stop() end
function ButtonLink:onExit() listener:stop() end
function ButtonLink:onResume() self:resumeListening() end
function ButtonLink:onLeaveStandby() self:resumeListening() end

function ButtonLink:addToMainMenu(menu_items)
    menu_items.buttonlink = {
        text = _("KOReader Button"),
        sorting_hint = "network",
        help_text = _([[Answer KOReader Button page turners on the local network, and start the HTTP server when one asks.]]),
        checked_func = function() return settings.enabled end,
        callback = function()
            settings.enabled = not settings.enabled
            G_reader_settings:saveSetting("buttonlink", settings)
            if settings.enabled then
                self:startListening(true)
            else
                listener:stop()
            end
        end,
    }
end

return ButtonLink
