var id = document.getElementById("drawflow");
const editor = new Drawflow(id);
editor.zoom_min = 0.3;
editor.draggable_inputs = false;
//editor.reroute = true;

function rawrpc(name, data) {
	let ret = null;
	$.ajax({
		async: false, // We talk to a local server anyway and sync code is so much nicer to work with than frelling callbacks
		url: "/rpc/"+name+".lua?"+btoa(JSON.stringify(data)),
		success: function(data, status, xhr) {
			ret = data;
		},
	});
	return ret;
}

function parseTCode(code) {
	var colors_to_rgb = {
		'BLACK': [0, 0, 0],
		'WHITE': [0xFF, 0xFF, 0xFF],
		'SLATE': [0x8C, 0x8C, 0x8C],
		'ORANGE': [0xFF, 0x77, 0x00],
		'RED': [0xC9, 0x00, 0x00],
		'GREEN': [0x00, 0x86, 0x45],
		'BLUE': [0x00, 0x00, 0xE3],
		'UMBER': [0x8E, 0x45, 0x00],
		'LIGHT_DARK': [0x50, 0x50, 0x50],
		'LIGHT_SLATE': [0xD1, 0xD1, 0xD1],
		'VIOLET': [0xC0, 0x00, 0xAF],
		'YELLOW': [0xFF, 0xFF, 0x00],
		'LIGHT_RED': [0xFF, 0x00, 0x68],
		'LIGHT_GREEN': [0x00, 0xFF, 0x00],
		'LIGHT_BLUE': [0x51, 0xDD, 0xFF],
		'LIGHT_UMBER': [0xD7, 0x8E, 0x45],
		'DARK_UMBER': [0x57, 0x5E, 0x25],

		'DARK_GREY': [67, 67, 67],
		'GREY': [127, 127, 127],

		'ROYAL_BLUE': [65, 105, 225],
		'AQUAMARINE': [127, 255, 212],
		'CADET_BLUE': [95, 158, 160],
		'STEEL_BLUE': [70, 130, 180],
		'TEAL': [0, 128, 128],
		'LIGHT_STEEL_BLUE': [176, 196, 222],
		'DARK_BLUE': [0x00, 0x00, 0x93],

		'PINK': [255, 192, 203],
		'GOLD': [255, 215, 0],
		'FIREBRICK': [178, 34, 34],
		'DARK_RED': [100, 0, 0],
		'VERY_DARK_RED': [50, 0, 0],
		'CRIMSON': [220, 20, 60],
		'MOCCASIN': [255, 228, 181],
		'KHAKI': [240, 230, 130],
		'SANDY_BROWN': [244, 164, 96],
		'SALMON': [250, 128, 114],

		'DARK_ORCHID': [153, 50, 204],
		'ORCHID': [218, 112, 214],
		'PURPLE': [128, 0, 139],

		'CHOCOLATE': [210, 105, 30],
		'DARK_KHAKI': [189, 183, 107],
		'TAN': [210, 180, 140],
		'DARK_TAN': [110, 80, 40],

		'HONEYDEW': [240, 255, 240],
		'ANTIQUE_WHITE': [250, 235, 215],
		'OLD_LACE': [253, 245, 230],
		'DARK_SLATE_GRAY': [47, 79, 79],

		'OLIVE_DRAB': [107, 142, 35],
		'DARK_SEA_GREEN': [143, 188, 143],
		'YELLOW_GREEN': [154, 205, 50],
		'DARK_GREEN': [50, 77, 12],
	};

	var split = code.split(/(#[^#]+#)/);
	var final = [];
	var tagged = false;

	split.forEach((s)=>{
		if (s.search('#') == -1) final.push(s);
		else {
			var style = '';
			var col = s.substr(1, s.length-2);
			if (col == "{bold}") {
				style = "font-weight: bold;";
			} else if (col == "{italic}") {
				style = "font-style: italic;";
			} else if (colors_to_rgb[col]) {
				col = colors_to_rgb[col];
				style = `color: rgb(${col[0]},${col[1]},${col[2]});`;
			} else {
				style = `color: #${col};`;
			}

			if (tagged) final.push("</span>");
			final.push(`<span style='${style}'>`);
			tagged = true;
		}
	});
	if (tagged) final.push("</span>");
	code = final.join("");


	code = code.replace(/<<<([^>]*)>>>/, `<span style='color: rgb(${colors_to_rgb.LIGHT_GREEN[0]}, ${colors_to_rgb.LIGHT_GREEN[1]}, ${colors_to_rgb.LIGHT_GREEN[2]}); font-style: italic;'>$1</span>`);
	code = code.replace(/\*\*([^*]*)\*\*/, `<span style='font-weight: bold;'>$1</span>`);
	return code;
}

var elements = document.getElementsByClassName('drag-drawflow');
for (var i = 0; i < elements.length; i++) {
	elements[i].addEventListener('touchend', drop, false);
	elements[i].addEventListener('touchmove', positionMobile, false);
	elements[i].addEventListener('touchstart', drag, false );
}

var mobile_item_selec = '';
var mobile_last_move = null;

function escapeHtmlNeverEmpty(html){
	var text = document.createTextNode(html);
	var p = document.createElement('p');
	p.appendChild(text);
	var code = "" + p.innerHTML;
	return code == "" ? " " : code;
}

function positionMobile(ev) {
	mobile_last_move = ev;
}

function allowDrop(ev) {
	ev.preventDefault();
}

function drag(ev) {
	if (ev.type === "touchstart") {
		mobile_item_selec = ev.target.closest(".drag-drawflow").getAttribute('data-node');
	} else {
		ev.dataTransfer.setData("node", ev.target.getAttribute('data-node'));
	}
}

function drop(ev) {
	if (ev.type === "touchend") {
		var parentdrawflow = document.elementFromPoint( mobile_last_move.touches[0].clientX, mobile_last_move.touches[0].clientY).closest("#drawflow");
		if(parentdrawflow != null) {
			addNodeToDrawFlow(mobile_item_selec, mobile_last_move.touches[0].clientX, mobile_last_move.touches[0].clientY);
		}
		mobile_item_selec = '';
	} else {
		ev.preventDefault();
		var data = ev.dataTransfer.getData("node");
		addNodeToDrawFlow(data, ev.clientX, ev.clientY);
	}
}

var transform = '';
function showpopup(e) {
	e.target.closest(".drawflow-node").style.zIndex = "9999";
	e.target.children[0].style.display = "block";
	//document.getElementById("modalfix").style.display = "block";

	//e.target.children[0].style.transform = 'translate('+translate.x+'px, '+translate.y+'px)';
	transform = editor.precanvas.style.transform;
	editor.precanvas.style.transform = '';
	editor.precanvas.style.left = editor.canvas_x +'px';
	editor.precanvas.style.top = editor.canvas_y +'px';
	console.log(transform);

	//e.target.children[0].style.top  =  -editor.canvas_y - editor.container.offsetTop +'px';
	//e.target.children[0].style.left  =  -editor.canvas_x  - editor.container.offsetLeft +'px';
	editor.editor_mode = "fixed";

}

function closemodal(e) {
	e.target.closest(".drawflow-node").style.zIndex = "2";
	e.target.parentElement.parentElement.style.display  ="none";
	//document.getElementById("modalfix").style.display = "none";
	editor.precanvas.style.transform = transform;
	editor.precanvas.style.left = '0px';
	editor.precanvas.style.top = '0px';
	editor.editor_mode = "edit";
}

function changeModule(event) {
	var all = document.querySelectorAll(".menu ul li");
		for (var i = 0; i < all.length; i++) {
			all[i].classList.remove('selected');
		}
	event.target.classList.add('selected');
}

function changeMode(option) {

//console.log(lock.id);
	if(option == 'lock') {
		lock.style.display = 'none';
		unlock.style.display = 'block';
	} else {
		lock.style.display = 'block';
		unlock.style.display = 'none';
	}

}

var quests = {};
var zones = {};
var factions = {};
var inven_slots = {};
var descriptors = {};
function update_datas() {
	var editables = JSON.parse(rawrpc("chat/load_editables"));
	var base = $('#modal-load ul');
	base.html("");
	editables.forEach((v) => {
		var list = [];
		v.list.forEach((f) => {
			list.push(`<li class='file' onclick="$.modal.close(); load_chat('${f}', '${v.short_name}');">${f}</li>`);
		});
		list = list.join("");
		base.append(`<li class='module'><div>${v.name} <span class='add-new' onclick="new_chat(null, '${v.short_name}');"><i class="far fa-plus-square"></i></span></div><ul>${list}</ul></li>`);
	});

	var data = JSON.parse(rawrpc("chat/load_datas"));
	quests = data.quests;
	zones = data.zones;
	factions = data.factions;
	inven_slots = data.inven_slots;
	descriptors = data.descriptors;
}
update_datas();

register_all_templates();

function update_node(e) {
	var nodeid = parseInt($(e).parents('div.drawflow-node').attr('id').replace('node-', ''));
	setTimeout(()=>{editor.updateConnectionNodes('node-'+nodeid)}, 2);	
}

editor.on('connectionCreated', function(evt){
	var node = editor.getNodeFromId(evt.output_id);
	if (node.outputs && node.outputs[evt.output_class] && node.outputs[evt.output_class].connections && node.outputs[evt.output_class].connections.length > 1) {
		// If we have more than 1 connection, remove the older one
		var v = node.outputs[evt.output_class].connections[0];
		editor.removeSingleConnection(evt.output_id, v.node, evt.output_class, v.output);
	}
});

function toggle_section(e) {
	$(e).find(".fa-chevron-up").toggle();
	$(e).find(".fa-chevron-down").toggle();
	$(e).parents('.list-items').find(".inside").toggle();
}

/******************************* Editable fields *********************************/
function format_value(self) {
	var v = self.val();
	if (v == "") v = " ";
	if (self.attr('data-editable') == 'te4text') {
		return parseTCode(v);
	} else {
		return v;
	}
}

$('body').on('click', '.editable', function(){
	var self = $(this);
	if (self.next().is('textarea')) {
		self.hide();
		self.next().show().focus();
	} else if (self.next().is('input')) {
		self.hide();
		self.next().show().focus();
	}
	update_node(self);
});
$('body').on('blur', '.editable', function(){
	var self = $(this);
	if (self.is('textarea')) {
		self.hide();
		self.prev().show().html(format_value(self));
	} else if (self.is('input')) {
		self.hide();
		self.prev().show().html(format_value(self));
	}
	if (self.hasClass('code')) hljs.highlightBlock(self.prev().get(0));
	update_node(self);
});

// Make editables work
var editable_working = false;
$.initialize('.editable', function(){
	if (editable_working) return;
	var self = $(this);

	var is_code = $(this).hasClass('code') ? " code" : "";

	if (self.is('textarea')) {
		var val = format_value(self);
		self.hide();
		self.before(`<pre class='editable ${is_code}'>`+val+"</pre>");
	} else if (self.is('input')) {
		var val = format_value(self);
		self.hide();
		if (self.attr('data-editable') == 'title') {
			self.before(`<span class='editable ${is_code}'>`+val+"</span>");
		} else {
			self.before(`<pre class='editable ${is_code}'>`+val+"</pre>");
		}
	}
});

$.initialize('pre.code', function(){
	hljs.highlightBlock(this);
});

$.initialize('.inputs .input', function(){
	if ($(this).hasClass('input_2')) {
		$(this).append('<i class="fas fa-arrow-circle-down"></i>');
	} else if ($(this).hasClass('input_3')) {
		$(this).append('<i class="fas fa-arrow-circle-up"></i>');
	} else {
		$(this).append('<i class="fas fa-arrow-circle-right"></i>');
	}
});
$.initialize('.outputs .output', function(){
	$(this).append('<i class="fas fa-arrow-circle-right"></i>');
});

editor.start();

/************************* Load/save **************************/
var cur_file = "test";
var cur_short_name = "tome";

function save_chat() {
	var res = rawrpc("chat/save", {file: cur_file, short_name: cur_short_name, data:JSON.stringify(editor.export().drawflow.Home.data, null, 4)});
	update_datas();

	if (res) {
		$.jGrowl('File saved!', {header: "System", life:1000})
	} else {
		$.jGrowl('File NOT SAVED! TE4 not responding', {header: "System", sticky:true})
	}
}

function load_chat(file, short_name) {
	dialog_nb = null;
	cur_file = file;
	cur_short_name = short_name;
	var data = JSON.parse(rawrpc("chat/load", {file: file, short_name: short_name}));
	editor.zoom_reset();
	editor.import({drawflow:{Home:{data:data}}});

	setTimeout(()=>{
		for (const [key, value] of Object.entries(editor.drawflow.drawflow.Home.data)) {
			editor.updateConnectionNodes('node-'+key);
		}
	}, 2);
}

var tmp_new_short_name = null;
function new_chat(action, short_name) {
	if (action == 'make' && tmp_new_short_name) {
		dialog_nb = null;
		cur_file = $('input#new_filename').val();
		cur_short_name = tmp_new_short_name;
		editor.zoom_reset();
		editor.clearModuleSelected();
		tmp_new_short_name = null;
	} else if (action == null && short_name) {
		tmp_new_short_name = short_name;
		$("#modal-new").modal();
	}
}

// TEST
load_chat('test', 'tareyal');