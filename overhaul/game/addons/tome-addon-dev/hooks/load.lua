local FSHelper = require "engine.i18nhelper.FSHelper"
class:bindHook("ToME:run", function()
    FSHelper:init()
end)