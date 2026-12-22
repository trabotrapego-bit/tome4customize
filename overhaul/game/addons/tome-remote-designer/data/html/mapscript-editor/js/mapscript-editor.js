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

var zones = {};
function update_datas() {
	var editables = JSON.parse(rawrpc("mapscript/load_editables"));
	var base = $('#modal-load ul');
	base.html("");
	editables.forEach((v) => {
		var list = [];
		v.list.forEach((f) => {
			list.push(`<li class='file' onclick="$.modal.close(); load_mapscript('${v.short_name}', '${f.zone}', '${f.file}');">${f.zone} / ${f.file}</li>`);
		});
		list = list.join("");
		base.append(`<li class='module'><div>${v.name} <span class='add-new' onclick="new_mapscript(null, '${v.short_name}');"><i class="far fa-plus-square"></i></span></div><ul>${list}</ul></li>`);
	});

	var data = JSON.parse(rawrpc("mapscript/load_datas"));
	zones = data.zones;
}
update_datas();

var editor = ace.edit("editor");
editor.setShowPrintMargin(false);
editor.setTheme("ace/theme/monokai");
editor.session.setMode("ace/mode/lua");

var cur_zone = "tareyal+fire-wyrm-cave"
var mapdata = null;
var preview_timer = null;
function previewrpc() {
	if (preview_timer) window.clearTimeout(preview_timer);
	preview_timer = window.setTimeout(function(){
		preview_timer = null;
		$.ajax({
			url: "/rpc/mapscript/run-script.lua?"+btoa(JSON.stringify({
				level: parseInt($('#level').val()),
				seed: parseInt($('#seed').val()),
				zone: cur_zone,
				data: editor.getValue(),
			})),
			success: function(data, status, xhr) {
				data = JSON.parse(data)
				mapdata = data;
				console.log(data);
				$('#mainmap').html(data.final);
			},
		});
	}, 400);
}

editor.session.on('change', previewrpc);
editor.on('changeSelection', function() {
	if (!mapdata) return;
	var lead = editor.getSelection().lead;
	var line = "line"+(lead.row+1);
	if (mapdata.tms[line]) $('#mainmap').html(mapdata.tms[line].data);
	else $('#mainmap').html(mapdata.final);
});
$('#level').change(previewrpc);
$('#seed').change(previewrpc);
previewrpc();

function load_mapscript(short_name, zone, file) {
	var data = rawrpc("mapscript/load", {file: file, short_name: short_name, zone: zone});
	if (short_name == "tome") cur_zone = zone;
	else cur_zone = short_name+"+"+zone;
	editor.setValue(data);
	editor.focus();
}
