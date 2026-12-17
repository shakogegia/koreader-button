--[[
Connects KOReader Button page turners to this reader, on demand.

Off by default, so the reader isn't kept awake for a button nobody is using.
Turned on (menu, gesture, or with KOReader if set), it turns on Wi-Fi if
needed and listens on UDP port 18080:

    button: KOREADER-BUTTON?             reader: KOREADER-HERE 18080 <model>
    button: KOREADER-TURN <seq> <pages>  reader: KOREADER-OK <seq>
                                              or KOREADER-NOBOOK <seq>

The button resends a turn with the same seq until it gets a reply, and a seq
turns the page only once, so a lost reply never turns two pages.

It turns itself off after some idle minutes without a press, when the reader
goes to sleep and when Wi-Fi goes down. If it turned Wi-Fi on, it turns it off.
--]]

local Device = require("device")
local Dispatcher = require("dispatcher")
local Event = require("ui/event")
local NetworkMgr = require("ui/network/manager")
local Notification = require("ui/widget/notification")
local UIManager = require("ui/uimanager")
local WidgetContainer = require("ui/widget/container/widgetcontainer")
local logger = require("logger")
local socket = require("socket")
local _ = require("gettext")
local T = require("ffi/util").template

local PORT = 18080
local QUERY = "KOREADER-BUTTON?"
-- How long to keep retrying a busy port. KOReader forks helper processes (cover
-- thumbnails and such), and a fork made while the socket was open keeps the
-- port bound until it exits, a few seconds after the plugin closed its copy.
local RETRY_SECONDS = 20
local IDLE_CHOICES = { 5, 15, 30, 60, 0 } -- 0: never

local settings = G_reader_settings:readSetting("buttonlink", {})
settings.enabled = nil -- from the always-on version
if settings.idle_minutes == nil then settings.idle_minutes = 15 end
if settings.status_bar == nil then settings.status_bar = true end

-- The plugin is instantiated again on every document load and reader/file
-- manager switch, so the session lives here, driven by the newest instance.
local session = {
    active = false,
    owner = nil,        -- newest ButtonLink instance
    udp = nil,
    wifi_ours = false,  -- we turned Wi-Fi on, so we turn it off
    last_contact = nil, -- os.time() of the button's last message
    last_seq = {},      -- per button address, the last turn's seq
}
local started_with_koreader = false

-- Kindles drop incoming packets unless a port is opened. Deleting first keeps
-- this from piling up duplicate rules if KOReader ever crashed with them in.
local function firewall(open)
    if not Device:isKindle() then return end
    local rules = {
        string.format("INPUT -p udp --dport %d -j ACCEPT", PORT),
        string.format("OUTPUT -p udp --sport %d -j ACCEPT", PORT),
    }
    for _i, rule in ipairs(rules) do
        os.execute("iptables -D " .. rule .. " 2>/dev/null")
        if open then
            os.execute("iptables -A " .. rule)
        end
    end
end

-- Programs KOReader starts, such as the SSH server, inherit its open sockets
-- and keep the port bound after KOReader closes them. Marking a socket
-- close-on-exec keeps it out of them.
local function closeOnExec(sock)
    pcall(function()
        local ffi = require("ffi")
        require("ffi/posix_h")
        -- F_SETFD and FD_CLOEXEC; older posix_h has no names for them
        ffi.C.fcntl(sock:getfd(), 2, ffi.cast("int", 1))
    end)
end

local function refreshFooter()
    local owner = session.owner
    local footer = owner and owner.ui and owner.ui.view and owner.ui.view.footer
    if footer then footer:maybeUpdateFooter() end
end

local function idleOff()
    session:stop(_("KOReader Button turned off: no presses for a while."))
end

local function scheduleIdleOff()
    UIManager:unschedule(idleOff)
    if settings.idle_minutes > 0 then
        UIManager:scheduleIn(settings.idle_minutes * 60, idleOff)
    end
end

function session:touch()
    self.last_contact = os.time()
    scheduleIdleOff()
end

-- Handles one datagram; returns an Event for UIManager when it was a turn.
function session:handle(data, ip, port)
    if data:sub(1, #QUERY) == QUERY then
        self.udp:sendto(string.format("KOREADER-HERE %d %s", PORT, Device.model or "KOReader"), ip, port)
        self:touch()
        logger.dbg("ButtonLink: answered", ip, port)
        return
    end

    local seq, pages = data:match("^KOREADER%-TURN (%d+) (%-?%d+)")
    pages = tonumber(pages)
    if not seq or not pages or pages == 0 or math.abs(pages) > 10 then return end

    local owner = self.owner
    local has_book = owner and owner.ui and owner.ui.document ~= nil
    if has_book and self.last_seq[ip] ~= seq then
        -- Reply first, turn after: the button waits for the reply, not the page.
        UIManager:nextTick(function()
            UIManager:sendEvent(Event:new("GotoViewRel", pages))
        end)
    end
    self.last_seq[ip] = seq
    self.udp:sendto(string.format("%s %s", has_book and "KOREADER-OK" or "KOREADER-NOBOOK", seq), ip, port)
    self:touch()
    -- Counts as a key press, so the reader doesn't fall asleep mid-chapter.
    return Event:new("InputEvent")
end

-- UIManager calls this as an iterator on every loop turn (every 50 ms while
-- any listener is registered). It handles waiting datagrams and yields an
-- event for each page turn; nil ends the turn.
function session:waitEvent()
    while self.udp do
        local data, ip, port = self.udp:receivefrom()
        if not data then return end
        local ev = self:handle(data, ip, port)
        if ev then return ev end
    end
end

function session:listen()
    if self.udp then return true end
    -- IPv4 on purpose: with no network up, "*" on a plain udp() socket can
    -- resolve to IPv6, which Kindles refuse ("address family not supported").
    local udp, err = (socket.udp4 or socket.udp)()
    if not udp then return false, err end
    local ok
    ok, err = udp:setsockname("0.0.0.0", PORT)
    if not ok then
        udp:close()
        return false, err
    end
    udp:settimeout(0)
    closeOnExec(udp)
    self.udp = udp
    firewall(true)
    UIManager:insertZMQ(self)
    logger.dbg("ButtonLink: listening on UDP port", PORT)
    return true
end

-- Closes the socket but keeps the session, for standby and document switches.
function session:pause()
    if not self.udp then return end
    UIManager:removeZMQ(self)
    self.udp:close()
    self.udp = nil
    firewall(false)
    logger.dbg("ButtonLink: stopped listening")
end

local function showListenError(err)
    local InfoMessage = require("ui/widget/infomessage")
    UIManager:show(InfoMessage:new{
        text = T(_("KOReader Button: cannot listen on UDP port %1.\n\n%2"), PORT, tostring(err)),
    })
end

local retry_until = nil

local function retryListen()
    if not session.active or session.udp then
        retry_until = nil
        return
    end
    local ok, err = session:listen()
    if ok then
        retry_until = nil
        logger.info("ButtonLink: listening on UDP port", PORT, "after a retry")
    elseif os.time() < retry_until then
        UIManager:scheduleIn(1, retryListen)
    else
        retry_until = nil
        logger.warn("ButtonLink: gave up on UDP port", PORT, err)
        showListenError(err)
    end
end

-- Returns false with the error only when it won't retry.
function session:resume()
    if not self.active then return true end
    local ok, err = self:listen()
    if ok then return true end
    logger.warn("ButtonLink: cannot listen on UDP port", PORT, err)
    if tostring(err):find("in use", 1, true) then
        if not retry_until then
            retry_until = os.time() + RETRY_SECONDS
            UIManager:scheduleIn(1, retryListen)
        end
        return true
    end
    return false, err
end

-- quiet: no notification (starting with KOReader or on wake).
function session:start(quiet)
    if self.active then return end
    self.active = true
    self.last_contact = nil
    if Device:hasWifiToggle() and not NetworkMgr:isWifiOn() then
        self.wifi_ours = true
        NetworkMgr:turnOnWifiAndWaitForConnection()
    end
    local ok, err = self:resume()
    if not ok then
        showListenError(err)
    elseif not quiet then
        Notification:notify(_("KOReader Button on: press it to turn a page."))
    end
    scheduleIdleOff()
    refreshFooter()
end

-- message: shown as a notification, or nil to stop quietly.
-- leave_wifi: don't touch Wi-Fi (it's going down anyway).
function session:stop(message, leave_wifi)
    if not self.active then return end
    self.active = false
    UIManager:unschedule(idleOff)
    UIManager:unschedule(retryListen)
    retry_until = nil
    self:pause()
    if self.wifi_ours and not leave_wifi and NetworkMgr:isWifiOn() then
        NetworkMgr:disableWifi()
    end
    self.wifi_ours = false
    refreshFooter()
    if message then Notification:notify(message) end
end

function session:toggle()
    if self.active then
        self:stop(_("KOReader Button off."))
    else
        self:start()
    end
end

local function statusText()
    if not session.active then
        return _("Off")
    elseif not session.last_contact then
        return _("On, waiting for the button")
    end
    local minutes = math.floor((os.time() - session.last_contact) / 60)
    if minutes < 1 then
        return _("Connected, last press just now")
    end
    return T(_("Connected, last press %1 min ago"), minutes)
end

local ButtonLink = WidgetContainer:extend{
    name = "buttonlink",
}

function ButtonLink:init()
    session.owner = self
    self:onDispatcherRegisterActions()
    self.ui.menu:registerToMainMenu(self)
    if settings.status_bar and self.ui.view and self.ui.view.footer then
        self.footer_content = function()
            if session.active then return _("Button") end
        end
        self.ui.view.footer:addAdditionalFooterContent(self.footer_content)
    end
    if settings.autostart and not started_with_koreader then
        started_with_koreader = true
        UIManager:nextTick(function() session:start(true) end)
    elseif session.active then
        session:resume()
    end
end

function ButtonLink:onDispatcherRegisterActions()
    Dispatcher:registerAction("toggle_koreader_button", {
        category = "none",
        event = "ToggleKOReaderButton",
        title = _("Toggle KOReader Button"),
        general = true,
    })
end

function ButtonLink:onToggleKOReaderButton()
    session:toggle()
    return true
end

function ButtonLink:onCloseWidget()
    if session.owner == self then
        session:pause()
        session.owner = nil
    end
end

-- Sleep ends the session: Wi-Fi goes down with it on most readers anyway.
function ButtonLink:onSuspend() session:stop(nil, true) end
function ButtonLink:onExit() session:stop(nil, true) end
function ButtonLink:onResume()
    if settings.autostart and session.owner == self then session:start(true) end
end
function ButtonLink:onEnterStandby() session:pause() end
function ButtonLink:onLeaveStandby()
    if session.owner == self then session:resume() end
end
-- If listening failed while Wi-Fi was still coming up, try again now.
function ButtonLink:onNetworkConnected()
    if session.owner == self then session:resume() end
end
function ButtonLink:onNetworkDisconnected()
    session:stop(_("KOReader Button off: Wi-Fi went down."), true)
end

function ButtonLink:addToMainMenu(menu_items)
    local idle_items = {}
    for _i, minutes in ipairs(IDLE_CHOICES) do
        table.insert(idle_items, {
            text = minutes > 0 and T(_("%1 min"), minutes) or _("Never"),
            radio = true,
            checked_func = function() return settings.idle_minutes == minutes end,
            callback = function()
                settings.idle_minutes = minutes
                G_reader_settings:saveSetting("buttonlink", settings)
                if session.active then scheduleIdleOff() end
            end,
        })
    end

    menu_items.buttonlink = {
        text_func = function()
            return T(_("KOReader Button: %1"), statusText())
        end,
        sorting_hint = "network",
        sub_item_table = {
            {
                text_func = function() return statusText() end,
                checked_func = function() return session.active end,
                keep_menu_open = true,
                callback = function(touchmenu_instance)
                    session:toggle()
                    touchmenu_instance:updateItems()
                end,
                separator = true,
            },
            {
                text = _("Turn on when KOReader starts or wakes"),
                checked_func = function() return settings.autostart == true end,
                callback = function()
                    settings.autostart = not settings.autostart or nil
                    G_reader_settings:saveSetting("buttonlink", settings)
                end,
            },
            {
                text_func = function()
                    if settings.idle_minutes == 0 then
                        return _("Turn off when idle: never")
                    end
                    return T(_("Turn off after %1 min without a press"), settings.idle_minutes)
                end,
                sub_item_table = idle_items,
            },
            {
                text = _("Show in status bar"),
                help_text = _([[Shows "Button" in the status bar while it is on, as the status bar's External content item. To see it next to your other items, tick "Show all selected items at once" in the status bar settings; otherwise it is one of the items a tap cycles through. Takes effect when the next book opens.]]),
                checked_func = function() return settings.status_bar end,
                callback = function()
                    settings.status_bar = not settings.status_bar
                    G_reader_settings:saveSetting("buttonlink", settings)
                end,
            },
        },
    }
end

return ButtonLink
