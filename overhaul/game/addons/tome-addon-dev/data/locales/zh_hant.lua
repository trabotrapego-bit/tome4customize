locale "zh_hant"
------------------------------------------------
section "tome-addon-dev/init.lua"

t("ToME Addon's Development Tools", "ToME 插件開發工具", "init.lua long_name")
t("Provides tools to develop and publish addons.", "提供開發和發佈插件的工具。", "init.lua description")

------------------------------------------------
section "tome-addon-dev/overload/engine/i18nhelper/ArrangeText.lua"

t([[[ERROR] format string error near '%s' of string %s
]], [[[ERROR] 格式化字符串錯誤位於'%s'，源字符串%s
]], "tformat")
t([[[WARNING]Mismatched tformat string:
        Source: %s %s
        Target: %s %s (args=%s)
]], [[[WARNING]tformat字符串不匹配:
        源: %s %s
        翻譯: %s %s (args=%s)
]], "log")
t([[[WARNING]Mismatched translation for %s(%s): 
Last occurance: %s (from section %s)
Current occurance: %s (from section %s)
]], [[[WARNING]翻譯內容不匹配 %s(%s): 
上次出現: %s (section %s)
本次出現: %s (section %s)
]], "log")
t("Success", "成功", "_t")
t([[Translation text checked.
Logs written to %s]], [[已檢查翻譯文件。
日誌目錄： %s]], "tformat")
t([[Translation text rearranged.
Logs written to %s]], [[翻譯文件編排完成。
日誌目錄： %s]], "tformat")
-- untranslated text
--[==[
t("\
-- new text\
", "\
-- new text\
", "_t")
t("\
-- untranslated text\
", "\
-- untranslated text\
", "_t")
t("\
-- old translated text\
", "\
-- old translated text\
", "_t")
--]==]


------------------------------------------------
section "tome-addon-dev/overload/engine/i18nhelper/Extractor.lua"

t("Luafish parse error on file %s: %s", "Luafish解析文件 %s 失敗: %s", "log")
t("Error writing file %s", "寫入 %s 時發生錯誤", "log")
t("MD5 matched for part %s, skipped.", "組件 %s MD5未變化，跳過。", "log")
t("Extracting text", "提取遊戲文本", "_t")
t("Processing source code of %s", "正在處理 %s 的源代碼", "tformat")
t("Success", "成功", "_t")
t("Translation text extracted.", "已提取遊戲文本。", "_t")
-- untranslated text
--[==[
t("error reading file %s", "error reading file %s", "log")
--]==]


------------------------------------------------
section "tome-addon-dev/overload/engine/i18nhelper/FSHelper.lua"

t("Error %s", "錯誤 %s", "log")
t("Calculating MD5", "正在計算MD5", "_t")
t("Calculating MD5 for %s", "正在計算 %s 的MD5", "tformat")

------------------------------------------------
section "tome-addon-dev/superload/mod/dialogs/debug/AddonDeveloper.lua"

t("Addon Developer", "插件開發", "_t")
t([[- Your profile has been enabled for addon uploading, you can go to #{italic}##LIGHT_BLUE#https://te4.org/addons/tome#LAST##{normal}# and upload your addon.
]], [[- 你的用戶賬戶支持插件上傳，你可以訪問 #{italic}##LIGHT_BLUE#https://te4.org/addons/tome#LAST##{normal}# 上傳插件。
]], "_t")
t("Archive for %s", "%s的壓縮包", "tformat")
t([[Addon archive created:
- Addon file: #LIGHT_GREEN#%s#LAST# in folder #{bold}#%s#{normal}#
- Addon MD5: #LIGHT_BLUE#%s#LAST# (this was copied to your clipboard)
%s
]], [[插件壓縮包已創建完成:
- 插件文件: #LIGHT_GREEN#%s#LAST# 位於文件夾 #{bold}#%s#{normal}#
- 插件MD5: #LIGHT_BLUE#%s#LAST# 已複製到剪貼板
%s
]], "_t")
t("Registering new addon", "正在註冊新插件", "_t")
t("Addon init.lua must contain a tags table, i.e: tags={'foo', 'bar'}", "插件init.lua必須包含tags表字段，例： tags={'foo', 'bar'}", "_t")
t("Addon init.lua must contain a description field", "插件init.lua必須包含description字段", "_t")
t("Addon: %s", "插件: %s", "tformat")
t("Addon #LIGHT_GREEN#%s#LAST# registered. You may now upload a version for it.", "插件 #LIGHT_GREEN#%s#LAST#已註冊。你可以開始上傳了。", "tformat")
t("Addon #LIGHT_RED#%s#LAST# not registered: %s", "插件#LIGHT_RED#%s#LAST#未能註冊: %s", "tformat")
t("unknown reason", "原因不明", "_t")
t("Uploading addon", "正在上傳插件", "_t")
t("Addon #LIGHT_GREEN#%s#LAST# uploaded, players may now play with it!", "插件#LIGHT_GREEN#%s#LAST#已上傳，其他玩家可以遊玩了！", "tformat")
t("Addon #LIGHT_RED#%s#LAST# not upload: %s", "插件#LIGHT_RED#%s#LAST#未能上傳: %s", "tformat")
t("Connecting to server", "正在連接到服務器", "_t")
t("Steam Workshop: %s", "Steam創意工坊: %s", "tformat")
t("Update error: %s", "上傳錯誤: %s", "tformat")
t("unknown", "未知", "_t")
t("Uploading addon to Steam Workshop", "正在將插件上傳到Steam創意工坊", "_t")
t("There was an error uploading the addon.", "上傳插件時發生錯誤", "_t")
t([[Addon succesfully uploaded to the Workshop.
You need to accept Steam Workshop Agreement in your Steam Client before the addon is visible to the community.]], [[插件已經上傳到Steam創意工坊。
你可能需要在你的Steam客戶端中接受Steam創意工坊許可協議，才能讓其他用戶看到你的插件。]], "_t")
t("Go to Workshop", "去創意工坊", "_t")
t("Later", "以後再說", "_t")
t("Addon succesfully uploaded to the Workshop.", "插件已經上傳到Steam創意工坊。", "_t")
t("Uploading addon preview to Steam Workshop", "正在上傳插件預覽圖到Steam創意工坊。", "_t")
t("There was an error uploading the addon preview.", "上傳插件預覽圖時發生錯誤。", "_t")
t("Addon update & preview succesfully uploaded to the Workshop.", "插件更新和預覽圖成功上傳到Steam創意工坊", "_t")
t("Addon update succesfully uploaded to the Workshop.", "插件更新成功上傳到Steam創意工坊", "_t")
t("Choose an addon for MD5", "選擇需要計算MD5的插件", "_t")
t("MD5 for %s", "%s的MD5", "tformat")
t([[Addon MD5: #LIGHT_BLUE#%s#LAST# (this was copied to your clipboard).
However you should'nt need that anymore, you can upload your addon directly from here.]], [[插件 MD5: #LIGHT_BLUE#%s#LAST# (已複製到剪貼板)。
不過你應該不需要它了，你可以直接在這裏上傳。]], "tformat")
t("Choose an addon to archive", "選擇需要壓縮的插件", "_t")
t("Choose an addon to register", "選擇需要註冊的插件", "_t")
t("Choose an addon to publish", "選擇需要發佈的插件", "_t")
t("Name for this addon's release", "插件的版本名稱", "_t")
t("Name", "名稱", "_t")
t("Choose an addon to publish to Steam Workshop (needs to have been published to te4.org first)", "選擇需要發佈到Steam創意工坊的插件（你需要先在te4.org上發佈）", "_t")
t("Addon preview", "插件預覽圖", "_t")
t([[Addons on Steam Workshop need a "preview" image for the listing.
The game has generated a default one, however it is best if you make a custom one and place it in the folder #LIGHT_GREEN#%s#LAST# named #LIGHT_BLUE#%s#LAST# (512x512 is a good size for it)
You can still upload now and place it later.]], [[Steam創意工坊上的插件需要一張預覽圖。
遊戲已經創建了一張默認的預覽圖，不過你最好自己製作一個，然後放置在文件夾#LIGHT_GREEN#%s#LAST#內，文件名爲#LIGHT_BLUE#%s#LAST#（512x512是一個合適的圖片大小）
You can still upload now and place it later.]], "_t")
t("Upload now", "現在上傳", "_t")
t("Wait", "等待", "_t")
t("Generate Addon's MD5", "生成插件MD5", "_t")
t("Register new Addon", "註冊新插件", "_t")
t("Publish Addon to te4.org", "將插件發佈到te4.org", "_t")
t("Publish Addon to Steam Workshop", "將插件發佈到Steam創意工坊", "_t")

------------------------------------------------
section "tome-addon-dev/superload/mod/dialogs/debug/ChooseTranslationParts.lua"

t("DEBUG -- Choose game parts", "DEBUG -- 選擇遊戲組件", "_t")
t([[Choose game parts you want to translated.
Unchecked parts will not be scanned, rearranged or released.
Your configuration will be lost after closing the game.
]], [[選擇你需要翻譯的遊戲組件。
未選中的組件不會被掃描，重排或發佈。
該選項退出遊戲後會重置。
]], "_t")
t("Checked", "已選擇", "_t")
t("Short name", "簡稱", "_t")
t("Long Name", "名稱", "_t")
t("Flip All", "全部反選", "_t")
t("Finish", "完成", "_t")
t("enabled", "已啓用", "_t")
t("disabled", "已禁用", "_t")

------------------------------------------------
section "tome-addon-dev/superload/mod/dialogs/debug/DebugMain.lua"

t("Addon Developer", "插件開發", "_t")
t("Translation Tool", "翻譯工具", "_t")

------------------------------------------------
section "tome-addon-dev/superload/mod/dialogs/debug/ExampleAddonMaker.lua"

t("DEBUG -- Create Translation Addon", "DEBUG -- 創造翻譯插件", "_t")
t("#LIGHT_GREEN#Locale Code:#LAST# ", "#LIGHT_GREEN#語言代碼:#LAST# ", "_t")
t("#LIGHT_GREEN#Language Name:#LAST# ", "#LIGHT_GREEN#語言名稱:#LAST# ", "_t")
t("Finish", "完成", "_t")
t("Cancel", "取消", "_t")
t("Failure", "失敗", "_t")
t("Addon %s already exists", "插件 %s 已存在", "tformat")
t([[Fail when copying file to /addons/%s:
%s]], [[未能拷貝文件到 /addons/%s:
%s]], "tformat")
t([[Addon %s successfully created
Newly created addon is stored in %s]], [[插件 %s 創建成功
插件存儲位置 %s]], "tformat")
t("Success", "成功", "_t")
t("\
ToME4 is about to relaunch and change locale to %s, proceed?", "\
ToME4 即將重啓並切換語言到 %s ，確定？", "tformat")
-- untranslated text
--[==[
t("", "", "_t")
--]==]


------------------------------------------------
section "tome-addon-dev/superload/mod/dialogs/debug/ReleaseTranslation.lua"

t("Choose addon", "選擇插件", "_t")
t("Choose the addon you want to copy translation file to.", "選擇你想要將翻譯文件拷貝去的插件", "_t")
t("Failure", "失敗", "_t")
t([[Fail when copying file to %s:
%s]], [[未能拷貝文件到 %s:
%s]], "tformat")
t("Success", "成功", "_t")
t([[Translation text copied to %s
Logs written to %s]], [[翻譯文本已複製到 %s
日誌位於 %s]], "tformat")

------------------------------------------------
section "tome-addon-dev/superload/mod/dialogs/debug/TranslationTool.lua"

t("Translation Toolkit", "翻譯工具包", "_t")
t("Change locale", "切換語言", "_t")
t("Enter locale code", "輸入語言代碼", "_t")
t("Change working locale (current: %s)", "切換語言代碼 (當前: %s)", "tformat")
t("Create translation addon", "創建翻譯插件", "_t")
t("Extract text index", "提取遊戲文本", "_t")
t("Rearrange translation files", "重排翻譯文件", "_t")
t("Check translation files", "檢查翻譯文件", "_t")
t("Release translation as addon", "發佈翻譯文件", "_t")
t("Choose which part to translate", "選擇待翻譯的組件", "_t")

