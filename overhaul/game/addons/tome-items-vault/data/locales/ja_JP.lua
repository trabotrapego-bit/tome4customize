locale "ja_JP"
------------------------------------------------
section "tome-items-vault/data/entities/fortress-grids.lua"

t("Item's Vault Control Orb", "アイテム保管オーブ", "entity name")

------------------------------------------------
section "tome-items-vault/init.lua"

t("Items Vault", "アイテム保管庫", "init.lua long_name")
t("Adds access to the items vault (donator feature). The items vault will let you upload a few unwanted items to your online profile and retrieve them on other characters.", "　アイテム保管庫が使えるようになります（寄付特典）不要なアイテムをいくつかオンラインプロフィールにアップロードして、他のキャラクターで引き出せます。", "init.lua description")

------------------------------------------------
section "tome-items-vault/overload/data/chats/items-vault-command-orb-offline.lua"

t("Transfering this item will place a level %d requirement on it, since it has no requirements. ", "　このアイテムを送ると装備するのにレベルが %d 以上必要になります。装備条件に特定の能力値が必要ないからです。", "tformat")
t("Some properties of the item will be lost upon transfer, since they are class- or talent-specific. ", "　転送すると消えてしまう能力もあります。特定のクラスやタレントに関するものが該当します。", "_t")
t([[*#LIGHT_GREEN#This orb seems to be some kind of interface to an extra-dimentional vault of items.
All your characters in alternate universes will be able to access it from here.
Only items from a validated game versions are uploadable.#WHITE#*

#CRIMSON#Offline mode#WHITE#: The item's vault works even without a network connection but items will thus only be saved on your computer and can not be shared to an other one.
The offline vault is only available when offline and contains 3 slots.]], [[*#LIGHT_GREEN#　異次元のアイテム保管庫を操作するオーブのようです。
　他の世界にいるキャラクターたちは誰でも、ここから保管庫にアクセスできます。
　プレイ中のゲームが有効なバージョンでない場合、アイテムはアップロードできません。#WHITE#*

#CRIMSON#オフラインモード#WHITE#: 
　ネットに繋がっていなくても保管庫は使えます。ただしこのＰＣで記録する形になり、共有はできません。
　オフラインモードはオフライン時専用で、３個保管しておけます。]], "_t")
t("[Place an item in the vault]", "アイテム転送", "_t")
t("Item's Vault", "アイテム保管庫", "_t")
t("You can not place an item in the vault from debug mode game.", "　デバッグモードではアイテムを送れません。", "_t")
t("Place an item in the Item's Vault", "アイテム転送", "_t")
t("Caution", "注意", "_t")
t("Continue?", "続行しますか？", "_t")
t("[Retrieve an item from the vault]", "アイテムを引き出す", "_t")
t("[Leave the orb alone]", "オーブから離れる", "_t")

------------------------------------------------
section "tome-items-vault/overload/data/chats/items-vault-command-orb.lua"

t("Transfering this item will place a level %d requirement on it, since it has no requirements. ", "　このアイテムを送ると装備するのにレベルが %d 以上必要になります。装備条件に特定の能力値が必要ないからです。", "tformat")
t("Some properties of the item will be lost upon transfer, since they are class- or talent-specific. ", "　転送すると消えてしまう能力もあります。特定のクラスやタレントに関するものが該当します。", "_t")
t([[*#LIGHT_GREEN#This orb seems to be some kind of interface to an extra-dimentional vault of items.
All your characters in alternate universes will be able to access it from here.
Only items from a validated game versions are uploadable.#WHITE#*

#GOLD#Donator's Feature#ANCIENT_WHITE#: Items are saved on the server, only donators have access to this feature and the number of items storable at once depends on your generosity.
I, DarkGod, the maker of this game want to personaly thank all donators because you people are keeping this game going. Thanks and enjoy!]], [[*#LIGHT_GREEN#　異次元のアイテム保管庫を操作するオーブのようです。
　他の世界にいるキャラクターたちは誰でも、ここから保管庫にアクセスできます。
　プレイ中のゲームが有効なバージョンでない場合、アイテムはアップロードできません。#WHITE#*

#GOLD#寄付特典#ANCIENT_WHITE#:
　アイテムはサーバー上に保管されます。これは寄付特典で、保管個数の上限は寄付金額に依存します。
　わたくし、このゲームの製作者であるDarkGodは寄付して頂いた方全員にこの場を借りてお礼を申し上げます。
　このゲームの開発を続けていられるのは皆さんのおかげです。引き続きゲームをお楽しみください！]], "_t")
t("\
#CRIMSON#Note for Steam Players#ANCIENT_WHITE#: This feature requires you to have registered a profile & bound it to steam (automatic if you register ingame) because it needs to store things on the server.\
Until you do so you will get an error.", "\
　#CRIMSON#Steam版プレイヤーの皆様へ#ANCIENT_WHITE#：この機能を利用するにはSteamにプロフィールを登録して同期させてください（ゲーム内で登録した場合は自動的に同期します）これはSteamのサーバーにアイテムを保存する機能だからです。 \
　これを実行しないとエラーが出ます。", "_t")
t("[Place an item in the vault]", "アイテム転送", "_t")
t("Item's Vault", "アイテム保管庫", "_t")
t("You can not place an item in the vault from an un-validated game.", "　アイテムを送れません。ゲームが有効なバージョンではありません。", "_t")
t("Place an item in the Item's Vault", "アイテム転送", "_t")
t("Caution", "注意", "_t")
t("Continue?", "続行しますか？", "_t")
t("[Retrieve an item from the vault]", "アイテムを引き出す", "_t")
t("#GOLD#I wish to help the funding of this game and donate#WHITE#", "#GOLD#ゲームに寄付したい#WHITE#", "_t")
t("[Leave the orb alone]", "オーブから離れる", "_t")

------------------------------------------------
section "tome-items-vault/overload/data/maps/items-vault/fortress.lua"

t("Psionic Metarial Retention", "超能力資材保管", "_t")
t("Temporal Locked Vault", "凍れる時の宝物庫", "_t")

------------------------------------------------
section "tome-items-vault/overload/mod/class/ItemsVaultDLC.lua"

t("the #GOLD#Item's Vault#WHITE#", "#GOLD#アイテム保管庫#WHITE#", "_t")
t("\
#CRIMSON#This item has been sent to the Item's Vault.", "\
#CRIMSON#　このアイテムは保管庫に送ったことがある。", "_t")
t("Transfering...", "転送・・・", "_t")
t("Teleporting object to the vault, please wait...", "　アイテム転送中。しばらくお待ちを・・・", "_t")
t("unknown reason", "　理由は不明です。", "_t")
t("#LIGHT_BLUE#You transfer %s to the online item's vault.", "#LIGHT_BLUE#%sをオンライン保管庫に転送", "logPlayer")
t("#LIGHT_RED#Error while transfering %s to the online item's vault, please retry later.", "#LIGHT_RED#%sの転送中にエラーが発生しました。後でもう一度試してください。", "logPlayer")
t("#CRIMSON#Server said: %s", "#CRIMSON#サーバーからの応答: %s", "logPlayer")
t("#LIGHT_BLUE#You transfer %s to the offline item's vault.", "#LIGHT_BLUE#%sをオフライン保管庫に転送", "logPlayer")
t("Teleporting object from the vault, please wait...", "　アイテム転送中。しばらくお待ちを・・・", "_t")
t("Transfer failed", "転送失敗", "_t")
t([[This item comes from a previous version and would not work in your current game.
To prevent the universe from imploding the item was not transfered from the vault.]], [[　このアイテムは古いバージョンで転送したもので、現行バージョンでは機能しません。
データがおかしくなるため、転送を中止しました。]], "_t")
t("Item's Vault", "アイテム保管庫", "_t")
t("Checking item's vault list, please wait...", "　アイテム一覧を確認中。しばらくお待ちを・・・", "_t")

------------------------------------------------
section "tome-items-vault/overload/mod/dialogs/ItemsVault.lua"

t("Item's Vault", "アイテム保管庫", "_t")
t("Impossible to contact the server, please wait a few minutes and try again.", "　サーバーに接続できません。しばらく後で試してみてください。", "_t")
t("Item's Vault (%d/%d)", "アイテム保管庫(%d/%d)", "tformat")
t([[Retrieve an item from the vault. When you place an item in the vault the paradox energies around it are so powerful you must wait one hour before retrieving it.
	#CRIMSON#Warning: while you *can* retrieve items made with previous versions of the game, no guarantee is given that the universe (or your character) will not explode.]], [[　アイテムの引き出しに関して。保管庫に送ったアイテムはパラドックスのエネルギーが非常に高いため、取り出すのに１時間待つ必要があります。
	#CRIMSON#　注意：古いバージョンで送ったアイテムも取り出せます「が」データがおかしくなる可能性があります。]], "_t")
t("Name", "名前", "_t")
t("Usable", "使用可能", "_t")
t("#LIGHT_GREEN#Yes", "#LIGHT_GREEN#引き出し可能", "_t")
t("#LIGHT_RED#In less than one minute", "#LIGHT_RED#あと一分以内", "_t")
t("#LIGHT_RED#In %d minutes", "#LIGHT_RED#あと %d 分", "tformat")
t("Cooldown", "待ち時間", "_t")
t("This item has been placed recently in the vault, you must wait a bit before removing it.", "　このアイテムは転送して間がありません。取り出すには少し待つ必要があります。", "_t")
t("#LIGHT_BLUE#You transfer %s from the online item's vault.", "#LIGHT_BLUE#%sをオンライン保管庫から取り出しました。", "log")
t("#LIGHT_RED#Error while transfering from the online item's vault, please retry later.", "#LIGHT_RED#転送中にエラーが発生しました。しばらく後で試してみてください。", "log")

------------------------------------------------
section "tome-items-vault/overload/mod/dialogs/ItemsVaultOffline.lua"

t("Item's Vault", "アイテム保管庫", "_t")
t("Impossible to contact the server, please wait a few minutes and try again.", "　サーバーに接続できません。しばらく後で試してみてください。", "_t")
t("Item's Vault (%d/%d)", "アイテム保管庫(%d/%d)", "tformat")
t([[Retrieve an item from the vault. When you place an item in the vault the paradox energies around it are so powerful you must wait one hour before retrieving it.
	#CRIMSON#Warning: while you *can* retrieve items made with previous versions of the game, no guarantee is given that the universe (or your character) will not explode.]], [[　アイテムの引き出しに関して。保管庫に送ったアイテムはパラドックスのエネルギーが非常に高いため、取り出すのに１時間待つ必要があります。
	#CRIMSON#　注意：古いバージョンで送ったアイテムも取り出せます「が」データがおかしくなる可能性があります。]], "_t")
t("Name", "名前", "_t")
t("Usable", "使用可能", "_t")
t("#LIGHT_GREEN#Yes", "#LIGHT_GREEN#引き出し可能", "_t")
t("#LIGHT_RED#In less than one minute", "#LIGHT_RED#あと一分以内", "_t")
t("#LIGHT_RED#In %d minutes", "#LIGHT_RED#あと %d 分", "tformat")
t("Cooldown", "待ち時間", "_t")
t("This item has been placed recently in the vault, you must wait a bit before removing it.", "　このアイテムは転送して間がありません。取り出すには少し待つ必要があります。", "_t")
t("#LIGHT_BLUE#You transfer %s from the offline item's vault.", "#LIGHT_BLUE#%sをオフライン保管庫から取り出しました。", "log")
t("#LIGHT_RED#Error while transfering from the offline item's vault, please retry later.", "#LIGHT_RED#転送中にエラーが発生しました。しばらく後で試してみてください。", "log")

