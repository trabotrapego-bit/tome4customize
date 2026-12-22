var dialog_nb = null;
var MAX_ANSWERS = 50;

function register_template(name, tpl) {
	var html = document.createElement("div");
	html.innerHTML = tpl;
	editor.registerNode(name, html);
	return html;
}

function register_all_templates() {
	/************************************************************
	  ** Lua
	 ************************************************************/
	register_template('lua-code', `
		<div>
			<div class="title-box"><i class="far fa-file-code"></i> Lua Action</div>
			<div class="box">
				<textarea class='code editable' df-code></textarea>
			</div>
		</div>
	`);
	register_template('lua-cond', `
		<div>
			<div class="title-box"><i class="far fa-file-code"></i> Lua Condition<div class="not-inverser"><input type="checkbox" name="check" df-not><label for="not-inverser"></label></div></div>
			<div class="box">
				<textarea class='code editable' df-code></textarea>
			</div>
		</div>
	`);

	/************************************************************
	  ** Quests
	 ************************************************************/
	var questoptions = [];
	quests.forEach((v)=>{
		questoptions.push(`<option value='${v}'>${v}</option>`);
	});
	questoptions = questoptions.join("");
	register_template('quest-cond', `
		<div>
			<div class="title-box"><i class="far fa-question-circle"></i> Quest Status Condition<div class="not-inverser"><input type="checkbox" name="check" df-not><label for="not-inverser"></label></div></div>
			<div class="box">
				<label>Quest:</label><select df-quest>${questoptions}</select>
				<label>Status:</label><select df-status>
					<option value="PENDING" style="color:#8d8d00;">Active</option>
					<option value="COMPLETED" style="color:#5fa65f;">Completed</option>
					<option value="DONE" style="color:green;">Done</option>
					<option value="FAILED" style="color:red;">Failed</option>
				</select>
				<label>Sub:</label><input type="text" df-sub>
			</div>
		</div>
	`);
	register_template('quest-has', `
		<div>
			<div class="title-box"><i class="far fa-question-circle"></i> Has Quest<div class="not-inverser"><input type="checkbox" name="check" df-not><label for="not-inverser"></label></div></div>
			<div class="box">
				<label>Quest:</label><select df-quest>${questoptions}</select>
				<label>Status:</label><select df-state>
					<option value="has" style="color:#8d8d00;">Has Quest</option>
					<option value="not" style="color:#5fa65f;">Does not have quest</option>
				</select>
			</div>
		</div>
	`);
	register_template('quest-set', `
		<div>
			<div class="title-box"><i class="far fa-question-circle"></i> Update Quest Status</div>
			<div class="box">
				<label>Quest:</label><select df-quest>${questoptions}</select>
				<label>Status:</label><select df-status>
					<option value="PENDING" style="color:#8d8d00;">Active</option>
					<option value="COMPLETED" style="color:#5fa65f;">Completed</option>
					<option value="DONE" style="color:green;">Done</option>
					<option value="FAILED" style="color:red;">Failed</option>
				</select>
				<label>Sub:</label><input type="text" df-sub>
			</div>
		</div>
	`);
	register_template('quest-give', `
		<div>
			<div class="title-box"><i class="far fa-question-circle"></i> Give Quest</div>
			<div class="box">
				<label>Quest:</label><select df-quest>${questoptions}</select>
			</div>
		</div>
	`);

	/************************************************************
	  ** Attributes
	 ************************************************************/
	register_template('attr-inc', `
		<div>
			<div class="title-box"><i class="fas fa-download"></i> Inc Attribute</div>
			<div class="box">
				<select df-who><option value="npc">On NPC</option><option value="player">On Player</option></select><br>
				<input type="text" df-attr>=
				<input type="text" df-value>
			</div>
		</div>
	`);
	register_template('attr-get', `
		<div>
			<div class="title-box"><i class="fas fa-upload"></i> Check Attribute<div class="not-inverser"><input type="checkbox" name="check" df-not><label for="not-inverser"></label></div></div>
			<div class="box">
				<select df-who><option value="npc">On NPC</option><option value="player">On Player</option></select><br>
				<input type="text" df-attr>
				<select style="width: 4em;" df-test>
					<option value="?">exists</option>
					<option value="!">missing</option>
					<option value="=">=</option>
					<option value=">">&gt;</option>
					<option value="<">&lt;</option>
					<option value=">=">&ge;</option>
					<option value="<=">&le;</option>
				</select>
				<input type="text" df-value>
			</div>
		</div>
	`);

	/************************************************************
	  ** Misc
	 ************************************************************/
	var zoneoptions = ["<option value='--'>Current One</option>"];
	zones.forEach((v)=>{
		zoneoptions.push(`<option value='${v}'>${v}</option>`);
	});
	zoneoptions = zoneoptions.join("");
	register_template('change-zone', `
		<div>
			<div class="title-box"><i class="fas fa-photo-video"></i> Change Zone</div>
			<div class="box">
				<input type="number" df-level>
				<select df-zone>${zoneoptions}</select>
			</div>
		</div>
	`);

	var factionoptions = [];
	factions.forEach((v)=>{
		factionoptions.push(`<option value='${v}'>${v}</option>`);
	});
	factionoptions = factionoptions.join("");
	register_template('set-faction-reaction', `
		<div>
			<div class="title-box"><i class="far fa-heart"></i> Set Faction Reaction</div>
			<div class="box">
				<select df-f1><option value='--player--'>[Player Faction]</option>${factionoptions}</select>
				<select df-f2><option value='--npc--'>[NPC Faction]</option>${factionoptions}</select>
				<input type="number" df-reaction>
			</div>
		</div>
	`);

	var slotsoptions = [];
	inven_slots.forEach((v)=>{
		slotsoptions.push(`<option value='${v}'>${v}</option>`);
	});
	slotsoptions = slotsoptions.join("");
	register_template('object-has', `
		<div>
			<div class="title-box"><i class="fas fa-vector-square"></i> Has Object <div class="not-inverser"><input type="checkbox" name="check" df-not><label for="not-inverser"></label></div></div>
			<div class="box">
				<select df-who><option value='player'>Player</option><option value='npc'>NPC</option></select>
				<select df-in><option value='all-inventories'>All Inventories</option><option value='worn-inventories'>Worn Inventories</option><option value='nonworn-inventories'>Non-Worn Inventories</option>${slotsoptions}</select><br>
				<input type="text" df-search_by>=<input type="text" df-search>
			</div>
		</div>
	`);

	register_template('unique', `
		<div>
			<div class="title-box"><i class="fas fa-fingerprint"></i> Only Once</div>
			<div class="box">
				<select df-store><option value='npc'>Store in NPC</option><option value='player'>Store in Player</option><option value='game'>Store in GameState</option></select><br>
				<input type="text" df-id>
			</div>
		</div>
	`);

	var desclist = [];
	var lasttype = null;
	desclist.push(`<datalist id='descriptor-types'>`);
	descriptors.forEach((b)=>{
		if (lasttype != b.type) {
			lasttype = b.type;
			desclist.push(`<option value="${b.type}">`);
		}
	});
	desclist.push(`</datalist>`);
	lasttype = null;
	descriptors.forEach((b)=>{
		if (lasttype != b.type) {
			if (lasttype != null) desclist.push(`</datalist>`);
			desclist.push(`<datalist id='descriptor-type-${b.type}'>`);
			lasttype = b.type;
		}
		desclist.push(`<option value="${b.name}">`);
	});
	if (lasttype != null) desclist.push(`</datalist>`);
	desclist = desclist.join("");
	register_template('birth-descriptor', `
		<div>
			<div class="title-box"><i class="fab fa-odnoklassniki-square"></i></i> Has Birth Descriptor <div class="not-inverser"><input type="checkbox" name="check" df-not><label for="not-inverser"></label></div></div>
			<div class="box">
				<input type="text" class="descriptor-types" list="descriptor-types" df-what>
				<input type="text" class="descriptor-type" list="descriptor-type-base" df-value>
				${desclist}
			</div>
		</div>
	`);

	/************************************************************
	  ** Bool
	 ************************************************************/
	register_template('not', `
		<div>
			<div class="title-box"><i class="far fa-minus-square"></i> Not</div>
			<div class="box">
				Negate previous
			</div>
		</div>
	`);
	register_template('or', `
		<div>
			<div class="title-box"><i class="fas fa-grip-lines-vertical"></i> Or</div>
			<div class="box">
				True if any conditions on the<br><strong>top/bottom-side inputs</strong> are true.
			</div>
		</div>
	`);

	/************************************************************
	  ** Entry Selector
	 ************************************************************/
	for (var i = 2; i <= MAX_ANSWERS; i++) {
		var answers = "";
		for (var a = 1; a <= i; a++) answers += `<div class='answer' data-answer-id='${a}'><a class='remove-answer' href='#' onclick='remove_selector_branch(this); return false;'><i class="far fa-minus-square"></i></a>Selector Branch ${a}></div>`;
		var chat_template = `
			<div class="title-box"><i class="fas fa-code-branch"></i> <input class='editable' data-editable='title' type='text' df-chatid></div>
			<div class="box">
				<textarea class='editable code' df-code></textarea>
				<hr>
				<div class='answers'>
					${answers}
					<a class='add-answer' href='#' onclick='add_selector_branch(this); return false;'><i class="far fa-plus-square"></i></a>
				</div>
			</div>`;
		var html = register_template('entry-selector'+i, chat_template);
		html.setAttribute('data-entry-selector-nb', i);
	}

	/************************************************************
	  ** Chat
	 ************************************************************/
	for (var i = 1; i <= MAX_ANSWERS; i++) {
		var answers = "";
		for (var a = 1; a <= i; a++) answers += `<div class='answer' data-answer-id='${a}'><a class='remove-answer' href='#' onclick='remove_answer(this); return false;'><i class="far fa-minus-square"></i></a><input type="text" class="editable" data-editable='te4text' df-answer${a}></div>`;
		var chat_template = `
			<div class="title-box"><i class="far fa-comments"></i> <input class='editable' data-editable='title' type='text' df-chatid></div>
			<div class="box">
				<textarea class='editable' data-editable='te4text' df-chat></textarea>
				<div class='dialog-preview'></div>
				<hr>
				<div class='answers'>
					${answers}
					<a class='add-answer' href='#' onclick='add_answer(this); return false;'><i class="far fa-plus-square"></i></a>
				</div>
			</div>`;
		var html = register_template('chat'+i, chat_template);
		html.setAttribute('data-chat-nb', i);
	}

	register_template('dynamic', `
			<div class="title-box"><i class="fas fa-file-code"></i> <input class='editable' data-editable='title' type='text' df-chatid></div>
			<div class="box">
				<p>Function must return text, answers</p>
				<textarea class='editable code' df-code></textarea>
			</div>`);

	register_template('swap-actor', `
		<div>
			<div class="title-box"><i class="fas fa-exchange-alt"></i> Swap Actor</div>
			<div class="box">
				<select df-custom><option value="id">Entity ID in the level</option><option value="false">Name/Image</option><option value="true">Custom</option></select><br>
				<div class='entity_id'>
					<input type="text" class="editable" df-id>
					<label>Pan Camera: <input type="checkbox" name="check" df-move_camera></label>
				</div>
				<div class='predefined'>
					<img>
					<input type="text" class="editable" df-name>
					<input type="text" class="editable" df-image>
				</div>
				<div class='custom'>
					<input type="text" class="editable code" df-def>
				</div>
			</div>
		</div>
	`);
}

function addNodeToDrawFlow(name, pos_x, pos_y) {
	if (editor.editor_mode === 'fixed') return false;
	pos_x = pos_x * ( editor.precanvas.clientWidth / (editor.precanvas.clientWidth * editor.zoom)) - (editor.precanvas.getBoundingClientRect().x * ( editor.precanvas.clientWidth / (editor.precanvas.clientWidth * editor.zoom)));
	pos_y = pos_y * ( editor.precanvas.clientHeight / (editor.precanvas.clientHeight * editor.zoom)) - (editor.precanvas.getBoundingClientRect().y * ( editor.precanvas.clientHeight / (editor.precanvas.clientHeight * editor.zoom)));

	var update_dialog_nb = function() {
		if (dialog_nb == null) {
			dialog_nb = 0;
			for (const [key, value] of Object.entries(editor.drawflow.drawflow.Home.data)) {
				if (value.data && value.data.chatid == "welcome") {
					dialog_nb = Math.max(dialog_nb, 1);
				} else if (value.data && value.data.chatid && value.data.chatid.search(/^chat[0-9]+$/) > -1) {
					dialog_nb = Math.max(dialog_nb, parseInt(value.data.chatid.substr(4)));
				}
			}
		}
		dialog_nb++;
	}

	switch (name) {
		case 'chat':
			update_dialog_nb();
			editor.addNode('chat', 1, 1, pos_x, pos_y, 'chat', { chatid: (dialog_nb == 1 ? 'welcome' : 'chat'+dialog_nb), "chat": '', answer1: ''}, 'chat1', true);
			break;
		case 'entry-selector':
			update_dialog_nb();
			editor.addNode('entry-selector', 1, 2, pos_x, pos_y, 'entry-selector', { chatid: (dialog_nb == 1 ? 'welcome' : 'chat'+dialog_nb), code: '' }, 'entry-selector2', true);
			break;
		case 'dynamic':
			update_dialog_nb();
			editor.addNode('dynamic', 1, 0, pos_x, pos_y, 'dynamic', { chatid: (dialog_nb == 1 ? 'welcome' : 'chat'+dialog_nb), code: '' }, 'dynamic', true);
			break;
		case 'lua-code':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { code: ''}, name, true);
			break;
		case 'lua-cond':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { not: false, code: ''}, name, true);
			break;
		case 'quest-give':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { quest: ''}, name, true);
			break;
		case 'quest-set':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { quest: '', status: 'COMPLETED', sub: ''}, name, true);
			break;
		case 'quest-has':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { not: false, quest: '', state: "has"}, name, true);
			break;
		case 'quest-cond':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { not: false, quest: '', status: 'COMPLETED', sub: ''}, name, true);
			break;
		case 'object-has':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { not: false, who: 'player', in: 'all-inventories', search_by: 'define_as', search: ''}, name, true);
			break;
		case 'swap-actor':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { custom: false, name: "Yaech", image: "npc/humanoid_yaech_yaech_psion.png", def: "" }, name, true);
			break;
		case 'change-zone':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { level: 1, zone: "--" }, name, true);
			break;
		case 'set-faction-reaction':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { f1: '--player--', f2: '--npc--', reaction: -100 }, name, true);
			break;
		case 'unique':
			var id = cur_short_name + "+" + cur_file + ":" + editor.nodeId;
			editor.addNode(name, 1, 1, pos_x, pos_y, name, { store: 'npc', id: id}, name, true);
			break;
		case 'not':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, {}, name, true);
			break;
		case 'or':
			editor.addNode(name, 3, 1, pos_x, pos_y, name, {}, name, true);
			break;
		case 'attr-inc':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, {who:"player", attr:'', value:''}, name, true);
			break;
		case 'attr-get':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, {not: false, who:"player", attr:'', value:'', test: '?'}, name, true);
			break;
		case 'birth-descriptor':
			editor.addNode(name, 1, 1, pos_x, pos_y, name, {not: false, what:'', value:''}, name, true);
			break;
		default:
	}
}



function add_selector_branch(e) {
	var nodeid = parseInt($(e).parents('div.drawflow-node').attr('id').replace('node-', ''));
	var answer_nb = 1 + parseInt($(e).parents('div[data-entry-selector-nb]').attr('data-entry-selector-nb'));
	if (answer_nb > MAX_ANSWERS) return;
	var node = editor.getNodeFromId(nodeid);
	var data = node.data;

	editor.removeNodeId('node-'+nodeid);
	var newid = editor.addNode('entry-selector', 1, answer_nb, node.pos_x, node.pos_y, 'entry-selector', data, 'entry-selector'+answer_nb, true);
	for (const [key, value] of Object.entries(node.inputs)) {
		value.connections.forEach((c) => {
			editor.addConnection(c.node, newid, c.input, key);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	for (const [key, value] of Object.entries(node.outputs)) {
		value.connections.forEach((c) => {
			editor.addConnection(newid, c.node, key, c.output);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	setTimeout(()=>{
		editor.updateConnectionNodes('node-'+newid);
	}, 2);
}

function remove_selector_branch(e) {
	var remove_answer_id = parseInt($(e).parents("div.answer[data-answer-id]").attr('data-answer-id'));
	var nodeid = parseInt($(e).parents('div.drawflow-node').attr('id').replace('node-', ''));
	var old_answer_nb = parseInt($(e).parents('div[data-entry-selector-nb]').attr('data-entry-selector-nb'));
	var answer_nb = old_answer_nb - 1;
	if (answer_nb < 1) return;
	var node = editor.getNodeFromId(nodeid);
	var data = node.data;

	editor.removeNodeId('node-'+nodeid);
	var newid = editor.addNode('entry-selector', 1, answer_nb, node.pos_x, node.pos_y, 'entry-selector', data, 'entry-selector'+answer_nb, true);
	for (const [key, value] of Object.entries(node.inputs)) {
		if (value.connections) value.connections.forEach((c) => {
			editor.addConnection(c.node, newid, c.input, key);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	for (const [key, value] of Object.entries(node.outputs)) {
		var keyid = key;
		var id = parseInt(key.substr(7));
		if (id == remove_answer_id) continue;
		if (id > remove_answer_id) keyid = "output_" + (id - 1);
		if (value.connections) value.connections.forEach((c) => {
			editor.addConnection(newid, c.node, keyid, c.output);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	setTimeout(()=>{editor.updateConnectionNodes('node-'+newid)}, 2);
}

function add_answer(e) {
	var nodeid = parseInt($(e).parents('div.drawflow-node').attr('id').replace('node-', ''));
	var answer_nb = 1 + parseInt($(e).parents('div[data-chat-nb]').attr('data-chat-nb'));
	if (answer_nb > MAX_ANSWERS) return;
	var node = editor.getNodeFromId(nodeid);
	var data = node.data;
	data["answer"+answer_nb] = "";

	editor.removeNodeId('node-'+nodeid);
	var newid = editor.addNode('chat', 1, answer_nb, node.pos_x, node.pos_y, 'chat', data, 'chat'+answer_nb, true);
	for (const [key, value] of Object.entries(node.inputs)) {
		value.connections.forEach((c) => {
			editor.addConnection(c.node, newid, c.input, key);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	for (const [key, value] of Object.entries(node.outputs)) {
		value.connections.forEach((c) => {
			editor.addConnection(newid, c.node, key, c.output);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	setTimeout(()=>{
		editor.updateConnectionNodes('node-'+newid);
		$('div#node-'+newid+' div[data-answer-id='+answer_nb+'] pre').click();
	}, 2);
}

function remove_answer(e) {
	var remove_answer_id = parseInt($(e).parents("div.answer[data-answer-id]").attr('data-answer-id'));
	var nodeid = parseInt($(e).parents('div.drawflow-node').attr('id').replace('node-', ''));
	var old_answer_nb = parseInt($(e).parents('div[data-chat-nb]').attr('data-chat-nb'));
	var answer_nb = old_answer_nb - 1;
	if (answer_nb < 1) return;
	var node = editor.getNodeFromId(nodeid);
	var data = node.data;

	// Move them up
	for (var i = remove_answer_id; i <= answer_nb; i++) data["answer"+i] = data["answer"+(i+1)];
	delete data["answer"+old_answer_nb];

	editor.removeNodeId('node-'+nodeid);
	var newid = editor.addNode('chat', 1, answer_nb, node.pos_x, node.pos_y, 'chat', data, 'chat'+answer_nb, true);
	for (const [key, value] of Object.entries(node.inputs)) {
		if (value.connections) value.connections.forEach((c) => {
			editor.addConnection(c.node, newid, c.input, key);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	for (const [key, value] of Object.entries(node.outputs)) {
		var keyid = key;
		var id = parseInt(key.substr(7));
		if (id == remove_answer_id) continue;
		if (id > remove_answer_id) keyid = "output_" + (id - 1);
		if (value.connections) value.connections.forEach((c) => {
			editor.addConnection(newid, c.node, keyid, c.output);
			setTimeout(()=>{editor.updateConnectionNodes('node-'+c.node)}, 2);
		});
	}
	setTimeout(()=>{editor.updateConnectionNodes('node-'+newid)}, 2);
}

$.initialize('div.chat div.answers, div.entry-selector div.answers', function(){ setTimeout(()=>{
	var self = $(this);
	var outputs = $(this).parents('.drawflow-node').find('div.outputs');
	outputs.css("position", "absolute").css("top", 0).css("right", 0);
	self.find(".answer").each(function(){
		var id = $(this).attr('data-answer-id');
		var o = outputs.find('.output_'+id);
		var p = $(this).position();
		o.css("position", "absolute").css("right", "-11px").css("top", p.top);
	});
	editor.updateConnectionNodes($(this).parents('.drawflow-node').attr('id'));
}, 1); });

$.initialize('div.swap-actor', function(){ setTimeout(()=>{
	var self = $(this);
	var update = function() {
		if ($(this).val() == "id") {
			self.find('.entity_id').show();
			self.find('.predefined').hide();
			self.find('.custom').hide();
		} else if ($(this).val() == "true") {
			self.find('.entity_id').hide();
			self.find('.predefined').hide();
			self.find('.custom').show();
		} else {
			self.find('.entity_id').hide();
			self.find('.predefined').show();
			self.find('.custom').hide();
		}
		editor.updateConnectionNodes($(this).parents('.drawflow-node').attr('id'));
	};
	self.find('select').each(update).change(update);
	var img = function(){
		self.find("img").attr('src', "/tome-images/shockbolt/"+$(this).val());
	};
	self.find('input[df-image]').each(img).change(img);
}, 1); });

var notid = 1;
$.initialize('div.not-inverser', function(){
	$(this).find("label").attr('for', 'not-inverser'+notid);
	$(this).find("input").attr('id', 'not-inverser'+notid);
	notid++;
});

$.initialize('input[list]', function(){
	$(this).datalist('200px', true);
});

$.initialize('input.descriptor-types', function(){
	var update = function(evt){
		$(this).parent().find('input[df-value]').attr('list', "descriptor-type-"+$(this).val()).datalist('200px', true);
		editor.updateNodeValue(evt);
	};
	$(this).change(update).on("autocompletechange", update).on("autocompleteclose", update);

	$(this).parent().find('input[df-value]').attr('list', "descriptor-type-"+$(this).val()).datalist('200px', true);
});

$.initialize('input.descriptor-type', function(){
	var update = function(evt){
		editor.updateNodeValue(evt);
	};
	$(this).change(update).on("autocompletechange", update).on("autocompleteclose", update);
});

