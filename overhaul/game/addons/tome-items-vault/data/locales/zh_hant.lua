locale "zh_hant"
------------------------------------------------
section "tome-items-vault/data/entities/fortress-grids.lua"

t("Item's Vault Control Orb", "共享倉庫控制水晶", "entity name")

------------------------------------------------
section "tome-items-vault/init.lua"

t("Items Vault", "共享倉庫", "init.lua long_name")
t("Adds access to the items vault (donator feature). The items vault will let you upload a few unwanted items to your online profile and retrieve them on other characters.", "允許訪問共享倉庫（捐贈者特權）。共享倉庫可以讓你將一些不想要的物品上傳，然後讓其他角色取回。", "init.lua description")

------------------------------------------------
section "tome-items-vault/overload/data/chats/items-vault-command-orb-offline.lua"

t("Transfering this item will place a level %d requirement on it, since it has no requirements. ", "由於該物品沒有等級限制，傳輸這個物品會給其施加%d的等級限制。", "tformat")
t("Some properties of the item will be lost upon transfer, since they are class- or talent-specific. ", "某些物品屬性將會在傳輸的時候丟失，因爲它們是部分職業/技能限定的。", "_t")
t([[*#LIGHT_GREEN#This orb seems to be some kind of interface to an extra-dimentional vault of items.
All your characters in alternate universes will be able to access it from here.
Only items from a validated game versions are uploadable.#WHITE#*

#CRIMSON#Offline mode#WHITE#: The item's vault works even without a network connection but items will thus only be saved on your computer and can not be shared to an other one.
The offline vault is only available when offline and contains 3 slots.]], [[*#LIGHT_GREEN#這個水晶球看起來像是一個訪問某個超次元物品倉庫的接口。
你在其他宇宙中的所有角色都可以從這裏訪問它。
只有經過驗證的遊戲版本中的物品才能上載。#WHITE#*

#CRIMSON#離線模式#WHITE#: 即使沒有網絡連接，共享倉庫也可以工作，但物品因此只能保存在您的計算機上，不能與其他電腦共享。
離線物品倉庫僅在離線時可用，有3個物品槽。]], "_t")
t("[Place an item in the vault]", "[將物品放入共享倉庫中]", "_t")
t("Item's Vault", "共享倉庫", "_t")
t("You can not place an item in the vault from debug mode game.", "你不能在調試模式遊戲下將物品放入共享倉庫。", "_t")
t("Place an item in the Item's Vault", "將物品放入共享倉庫", "_t")
t("Caution", "注意", "_t")
t("Continue?", "繼續嗎？", "_t")
t("[Retrieve an item from the vault]", "[從共享倉庫中取回物品]", "_t")
t("[Leave the orb alone]", "[離開水晶球]", "_t")

------------------------------------------------
section "tome-items-vault/overload/data/chats/items-vault-command-orb.lua"

t("Transfering this item will place a level %d requirement on it, since it has no requirements. ", "由於該物品沒有等級限制，傳輸這個物品會給其施加%d的等級限制。", "tformat")
t("Some properties of the item will be lost upon transfer, since they are class- or talent-specific. ", "某些物品屬性將會在傳輸的時候丟失，因爲它們是部分職業/技能限定的。", "_t")
t([[*#LIGHT_GREEN#This orb seems to be some kind of interface to an extra-dimentional vault of items.
All your characters in alternate universes will be able to access it from here.
Only items from a validated game versions are uploadable.#WHITE#*

#GOLD#Donator's Feature#ANCIENT_WHITE#: Items are saved on the server, only donators have access to this feature and the number of items storable at once depends on your generosity.
I, DarkGod, the maker of this game want to personaly thank all donators because you people are keeping this game going. Thanks and enjoy!]], [[*#LIGHT_GREEN#這個水晶球看起來像是一個訪問某個超次元物品倉庫的接口。
你在其他宇宙中的所有角色都可以從這裏訪問它。
只有經過驗證的遊戲版本中的物品才能上載。#WHITE#*

#GOLD#捐贈者特權#ANCIENT_WHITE#: 物品保存在服務器上，只有捐贈者有權使用此功能，同時存儲的物品數量取決於您的慷慨程度。
我，DarkGod，這個遊戲的製作人，想要親自感謝所有的捐贈者，是你們讓這個遊戲繼續下去。謝謝，好好享受!]], "_t")
t("\
#CRIMSON#Note for Steam Players#ANCIENT_WHITE#: This feature requires you to have registered a profile & bound it to steam (automatic if you register ingame) because it needs to store things on the server.\
Until you do so you will get an error.", "\
#CRIMSON#對Steam玩家的提醒#ANCIENT_WHITE#: 因爲這項功能需要你在服務器上存儲數據，使用共享倉庫需要你註冊了遊戲賬戶，並將其綁定到Steam（如果你在遊戲內註冊，這個過程將會自動完成）。\
否則，你將會遇到一個錯誤", "_t")
t("[Place an item in the vault]", "[將物品放入共享倉庫中]", "_t")
t("Item's Vault", "共享倉庫", "_t")
t("You can not place an item in the vault from an un-validated game.", "你不能從未驗證的遊戲版本里將物品放入共享倉庫。", "_t")
t("Place an item in the Item's Vault", "將物品放入共享倉庫", "_t")
t("Caution", "注意", "_t")
t("Continue?", "繼續嗎？", "_t")
t("[Retrieve an item from the vault]", "[從共享倉庫中取回物品]", "_t")
t("#GOLD#I wish to help the funding of this game and donate#WHITE#", "#GOLD#我想幫助這個遊戲的資金，並且捐贈這個遊戲#WHITE#", "_t")
t("[Leave the orb alone]", "[離開水晶球]", "_t")

------------------------------------------------
section "tome-items-vault/overload/data/maps/items-vault/fortress.lua"

t("Psionic Metarial Retention", "靈能財產保存器", "_t")
t("Temporal Locked Vault", "時空鎖定的寶庫", "_t")

------------------------------------------------
section "tome-items-vault/overload/mod/class/ItemsVaultDLC.lua"

t("the #GOLD#Item's Vault#WHITE#", "#GOLD#共享倉庫#WHITE#", "_t")
t("\
#CRIMSON#This item has been sent to the Item's Vault.", "\
#CRIMSON#這個物品已被上傳到共享倉庫", "_t")
t("Transfering...", "傳輸中…", "_t")
t("Teleporting object to the vault, please wait...", "正在將物品傳輸到共享倉庫，請稍候…", "_t")
t("unknown reason", "原因不明", "_t")
t("#LIGHT_BLUE#You transfer %s to the online item's vault.", "#LIGHT_BLUE#你將%s傳輸到在想共享倉庫。", "logPlayer")
t("#LIGHT_RED#Error while transfering %s to the online item's vault, please retry later.", "#LIGHT_RED#將物品%s傳輸到在線共享倉庫時發生錯誤，請稍後再試", "logPlayer")
t("#CRIMSON#Server said: %s", "#CRIMSON#服務器信息: %s", "logPlayer")
t("#LIGHT_BLUE#You transfer %s to the offline item's vault.", "#LIGHT_BLUE#你將%s傳輸到離線共享倉庫", "logPlayer")
t("Teleporting object from the vault, please wait...", "正在從共享倉庫中接收物品，請稍候…", "_t")
t("Transfer failed", "傳輸失敗", "_t")
t([[This item comes from a previous version and would not work in your current game.
To prevent the universe from imploding the item was not transfered from the vault.]], [[這一物品來自以前的遊戲版本，無法在當前遊戲中工作。
爲了防止當前宇宙發生問題，你無法從共享倉庫中取回這個物品。]], "_t")
t("Item's Vault", "共享倉庫", "_t")
t("Checking item's vault list, please wait...", "正在檢查共享倉庫列表，請稍候…", "_t")

------------------------------------------------
section "tome-items-vault/overload/mod/dialogs/ItemsVault.lua"

t("Item's Vault", "共享倉庫", "_t")
t("Impossible to contact the server, please wait a few minutes and try again.", "無法連接到服務器，請稍候幾分鐘，然後重試。", "_t")
t("Item's Vault (%d/%d)", "共享倉庫 (%d/%d)", "tformat")
t([[Retrieve an item from the vault. When you place an item in the vault the paradox energies around it are so powerful you must wait one hour before retrieving it.
	#CRIMSON#Warning: while you *can* retrieve items made with previous versions of the game, no guarantee is given that the universe (or your character) will not explode.]], [[從共享倉庫中拿取物品。當你將物品放入共享倉庫的時候，會產生強大的悖論能量，你需要等待1小時才能取回它。
	#CRIMSON#警告: 儘管你 *可以* 取回來自以前遊戲版本的物品，沒有人保證這不會導致你的遊戲（或你的角色）崩潰。]], "_t")
t("Name", "名稱", "_t")
t("Usable", "可用", "_t")
t("#LIGHT_GREEN#Yes", "#LIGHT_GREEN#是", "_t")
t("#LIGHT_RED#In less than one minute", "#LIGHT_RED#剩餘小於1分鐘", "_t")
t("#LIGHT_RED#In %d minutes", "#LIGHT_RED#剩餘約%d分鐘", "tformat")
t("Cooldown", "冷卻時間", "_t")
t("This item has been placed recently in the vault, you must wait a bit before removing it.", "該物品剛剛被放入共享倉庫，你需要等待一段時間才能將其移除", "_t")
t("#LIGHT_BLUE#You transfer %s from the online item's vault.", "#LIGHT_BLUE#你從在線共享倉庫中取回物品%s。", "log")
t("#LIGHT_RED#Error while transfering from the online item's vault, please retry later.", "#LIGHT_RED#從在線共享倉庫中獲取物品失敗，請稍候再試。", "log")

------------------------------------------------
section "tome-items-vault/overload/mod/dialogs/ItemsVaultOffline.lua"

t("Item's Vault", "共享倉庫", "_t")
t("Impossible to contact the server, please wait a few minutes and try again.", "無法連接到服務器，請稍候幾分鐘，然後重試。", "_t")
t("Item's Vault (%d/%d)", "共享倉庫 (%d/%d)", "tformat")
t([[Retrieve an item from the vault. When you place an item in the vault the paradox energies around it are so powerful you must wait one hour before retrieving it.
	#CRIMSON#Warning: while you *can* retrieve items made with previous versions of the game, no guarantee is given that the universe (or your character) will not explode.]], [[從共享倉庫中拿取物品。當你將物品放入共享倉庫的時候，會產生強大的悖論能量，你需要等待1小時才能取回它。
	#CRIMSON#警告: 儘管你 *可以* 取回來自以前遊戲版本的物品，沒有人保證這不會導致你的遊戲（或你的角色）崩潰。]], "_t")
t("Name", "名稱", "_t")
t("Usable", "可用", "_t")
t("#LIGHT_GREEN#Yes", "#LIGHT_GREEN#是", "_t")
t("#LIGHT_RED#In less than one minute", "#LIGHT_RED#剩餘小於1分鐘", "_t")
t("#LIGHT_RED#In %d minutes", "#LIGHT_RED#剩餘約%d分鐘", "tformat")
t("Cooldown", "冷卻時間", "_t")
t("This item has been placed recently in the vault, you must wait a bit before removing it.", "該物品剛剛被放入共享倉庫，你需要等待一段時間才能將其移除", "_t")
t("#LIGHT_BLUE#You transfer %s from the offline item's vault.", "#LIGHT_BLUE#你從離線共享倉庫中取回物品%s。", "log")
t("#LIGHT_RED#Error while transfering from the offline item's vault, please retry later.", "#LIGHT_RED#從離線共享倉庫中獲取物品失敗，請稍候再試。", "log")

