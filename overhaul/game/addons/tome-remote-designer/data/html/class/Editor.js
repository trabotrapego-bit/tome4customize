// ToME - Tales of Maj'Eyal
// Copyright (C) 2009 - 2017 Nicolas Casalini
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with this program.  If not, see <http://www.gnu.org/licenses/>.
//
// Nicolas Casalini "DarkGod"
// darkgod@te4.org

class Editor {
	constructor() {		
		// Compile all handlebars templates
		let tpls = {};
		this.templates = tpls;
		$('.hbs-template-source').each(function() {
			let source   = $(this)[0].innerHTML;
			let template = Handlebars.compile(source);
			tpls[$(this).attr('id').substring(4)] = template;
		})

		this.game_data = this.rpc('game-edit-data-export');
		// console.log(this.game_data)

		let self = this;
		Handlebars.registerHelper('include', function(tpl, env) {
			return new Handlebars.SafeString(self.template(tpl, env));
		});
		Handlebars.registerHelper('nl2br', function(v) {
			v = v ? v : "";
			return new Handlebars.SafeString(v.replace(/\n/g, '<br/>'));
		});
		Handlebars.registerHelper('percent', function(v) {
			return new Handlebars.SafeString((v * 100) + "%");
		});
		Handlebars.registerHelper('eachlua', function(env, options) {
			let ret = "";
			for(let i of env) {
				ret = ret + options.fn(i);
			}
			return ret;
		});
		Handlebars.registerHelper('ifEqual', function(c1, c2, options) {
			if (""+c1 == ""+c2) {
				return options.fn(this);
			}
		});
		Handlebars.registerHelper('ifNotEqual', function(c1, c2, options) {
			if (""+c1 != ""+c2) {
				return options.fn(this);
			}
		});
		Handlebars.registerHelper('ifType', function(v, type, options) {
			if (typeof v == type) {
				return options.fn(this);
			}
		});
		Handlebars.registerHelper('valueOr', function(v, def) {
			return v ? v : def;
		});
		Handlebars.registerHelper('findEntry', function(findin, findfield, findwhat, resultfield, options) {
			for (let e of findin) {
				if (e[findfield] == findwhat) {
					return e[resultfield];
				}
			}
			return "--UNKNOWN VALUE--";
		});

		// Fold fieldsets and remember they are folded
		self.fieldset_reduced = {};
		$(document).on('click', 'fieldset legend', function(){
			let id = $(this).parent().attr('id');
			$(this).parent().toggleClass('reduced');
			self.fieldset_reduced[id] = $(this).parent().hasClass('reduced');
		});
		$.onCreate('fieldset[id]', function(e){
			let id = $(e).attr('id');
			if (self.fieldset_reduced[id]) $(e).addClass('reduced');
		}, true);
	}

	start() {
		let self = this;
		self.code_editor_html = $('#code-editor-dialog');
		if (self.code_editor_html[0]) {
			self.code_editor_data = {};
			self.code_editor = ace.edit(self.code_editor_html.find('#code-editor')[0]);
			self.code_editor.setTheme("ace/theme/monokai");
			self.code_editor.getSession().setMode("ace/mode/lua");
			self.code_editor.getSession().setTabSize(8);
			self.code_editor.getSession().setUseSoftTabs(false);
			self.code_editor.setShowPrintMargin(false);
			self.code_editor.setShowInvisibles(false);

			self.code_editor_html.dialog({
				autoOpen: false,
				modal: true,
				width: document.documentElement.clientWidth * 0.6,
				height: document.documentElement.clientHeight * 0.8,
				dialogClass: 'te4-dialog',
				resize: function(event, ui) { self.code_editor.resize(); },
				beforeClose: function(event, ui) {
					let has_errors = false;
					var annot = self.code_editor.getSession().getAnnotations();
					for (var key in annot){
						if (annot.hasOwnProperty(key) && annot[key].type == "error") {
							console.log(annot[key]);
							has_errors = true;
						}
					}		

					let finish = function() {
						if (self.code_editor_data.on_end) { self.code_editor_data.on_end(self.code_editor); self.code_editor_data.on_end = null; }					
					}

					if (!has_errors || self.code_editor_data.ignore_errors) {
						finish();
						return true;
					} else {
						let currentScroll = $(window).scrollTop();
						$("<div title='Errors detected!'>Your code shows errors, are you sure you want to save?</div>").dialog({
							resizable: false,
							height: "auto",
							width: 400,
							modal: true,
							dialogClass: 'te4-dialog',
							buttons: {
								"Save Anyway": function() {
									$(this).dialog("close");
									self.code_editor_data.ignore_errors = true;
									self.code_editor_html.dialog("close");
									$(window).scrollTop(currentScroll); // Shit why do I have to to that? if I dont, second time dialog opens it scrolls to top ..
								},
								Cancel: function() {
									$(this).dialog("close");
									$(window).scrollTop(currentScroll); // Shit why do I have to to that? if I dont, second time dialog opens it scrolls to top ..
								}
							}
						});
						return false;
					}
				},
			})
		}
	}

	// Paths with with strings containing " will fail!
	encodePath(bpath, ...adds) {
		let path = [...bpath];
		if (adds) for (let p of adds) path.push(p);
		
		let str = "";
		let first = true;
		for (let p of path) {
			if (first) first = false;
			else str += '@';
			if (typeof p == "string") {
				str += '"'+p+'"';
			} else {
				str += p;
			}
		}
		return str;
	}

	decodePath(str) {
		let elems = str.split('@');
		let res = [];
		for (let e of elems) {
			if (e.substring(0, 1) == '"') {
				res.push(e.substring(1, e.length - 1));
			} else {
				res.push(parseFloat(e));
			}
		}
		return res;
	}

	hasTemplate(id) {
		return this.templates[id] ? true : false;
	}

	template(id, env) {
		// console.log("Rendering template: "+id);
		return this.templates[id](env);
	}

	templateIn(inelement, id, env) {
		if (!inelement) inelement = '#editor';
		$(inelement).html(this.template(id, env));
	}

	rpc(name) {
		let ret = null;
		$.ajax({
			async: false, // We talk to a local server anyway and sync code is so much nicer to work with than frelling callbacks
			url: "/rpc/"+name+".lua",
			success: function(data, status, xhr) {
				ret = JSON.parse(data);
			},
		});
		return ret;
	}
	rawrpc(name) {
		let ret = null;
		$.ajax({
			async: false, // We talk to a local server anyway and sync code is so much nicer to work with than frelling callbacks
			url: "/rpc/"+name+".lua",
			success: function(data, status, xhr) {
				ret = data;
			},
		});
		return ret;
	}

	statusBar(str) {
		console.log("Statusbar message: "+str);
		$('#statusbar').html(str).show(200).delay(3000).hide(500);
	}

	setupFields() {
		let self = this;
		self.on_field_custom = {};
		self.on_field_tpl = {};

		$(document).on('click', 'code.language-lua[data-type=function]', function(event){ self.editFunction($(this)); });
	}

	reloadData(path) {		
	}

	editFunction(elem) {
		let self = this;
		let path = self.decodePath(elem.attr("data-path"));
		let currentScroll = $(window).scrollTop();

		setTimeout(function(){
			self.code_editor.setValue(self.ld.get([...path, "__inline_fct"]));
			self.code_editor_html.dialog("open");
			self.code_editor.gotoLine(2, 1); // Assume first line is function(...) and second line is correctly indented with a tab
			self.code_editor.resize();
			self.code_editor_data.on_end = function(editor) {
				let code = editor.getValue();
				self.ld.set([...path, "__inline_fct"], code);
				self.reloadData(path);
			}
			$(window).scrollTop(currentScroll); // Shit why do I have to to that? if I dont, second time dialog opens it scrolls to top ..
		}, 0);
	}
}
