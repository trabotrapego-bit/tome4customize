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

class EntityEditor extends Editor {
	constructor() {	
		super();
		let self = this;
		self.ld = new LuaData();
		self.pd = this.ld.asProxyFull();

		self.setupFields();
	}

	setCurrentList(list) {
		this.current_list = list;
	}

	resetListedFields() {
		this.listed_fields = {};
	}

	onEntityLoad() {
		let self = this;

		// Erase empty ones
		$('#mainpane fieldset div.fieldset-content').each(function(){
			let data = $(this).html();
			if (data.match(/^\s*$/)) $(this).parent("fieldset").hide();
		});

		// Reorder to put resolvers and callbacks last
		let parent = $('fieldset.unbound-resolvers').parent("div")[0];
		$('fieldset.unbound-resolvers').appendTo(parent);
		parent = $('fieldset.callback-functions').parent("div")[0];
		$('fieldset.callback-functions').appendTo(parent);

		// Enable tooltips
		$('div.qtip').remove();
		$('[title!=""]').qtip();

		$('pre code').each(function(i, block) {
			hljs.highlightBlock(block);
		});

		// Fix checkbox .. ugh
		checkboxFix();

		// Sliders
		$('span.field-data-editable[data-type=percent]').each(function(){ self.editPercent( $(this) ); });
	}

	findResolver(env, resolverkind) {
		for (let e of env) {
			if (e.type == "resolver") {
				if (e.val.__resolver == resolverkind) {
					return e;
				}
			}
		}		
	}

	setupFields() {
		super.setupFields();
		let self = this;

		Handlebars.registerHelper('entityField', function(name, env, field) {
			if (name == '--auto--') name = field;
			if (name) name += ": ";
			// console.log("FIELD:",name, field, "in env:", env);
			let path = env[LUADATA_PATH](field, true);
			let status = env[LUADATA_STATUS](field);
			let type = env[LUADATA_TYPE](field);
			
			if (self.on_field_custom[field]) {
				return new Handlebars.SafeString(self.on_field_custom[field](path, status, type, name, env, field));
			} else {
				self.listed_fields[self.encodePath(path)] = true;
				let tpl_kind = "entity-field-type-"+field;
				if (self.on_field_tpl[field]) tpl_kind = self.on_field_tpl[field];
				if (self.hasTemplate(tpl_kind)) {
					return new Handlebars.SafeString(self.template(tpl_kind, {game_data: self.game_data, path:self.encodePath(path), name:name, status:status, type:type, fieldname:field, field:env[field], env: env, list: self.pd}));
				} else {
					return new Handlebars.SafeString(self.template("entity-field-"+type, {game_data: self.game_data, path:self.encodePath(path), name:name, status:status, type:type, fieldname:field, field:env[field], env: env, list: self.pd}));
				}
			}
		});
		Handlebars.registerHelper('entityDisplay', function(env) {
			if (name) name += ": ";
			let path = env[LUADATA_PATH](null, true);
			self.listed_fields[self.encodePath(path, "display")] = true;
			self.listed_fields[self.encodePath(path, "color")] = true;
			
			// console.log(name+field+" => "+type+" / "+status+" on path "+self.encodePath(path));
			return new Handlebars.SafeString(self.template("entity-field-type-display", {path:self.encodePath(path), char:env.display, color:env.color}));
		});
		Handlebars.registerHelper('entityTalents', function(env, field) {
			let path = env[LUADATA_PATH](null, true);
			self.listed_fields[self.encodePath(path, field)] = true;
			let talents = [];
			for (let tdef of env[field][1]) {				
				let tpath = [];
				self.ld.flattenPath(tpath, [...path, field, 1, tdef.key]);
				talents.push({
					id: tdef.key,
					path: self.encodePath(tpath),
					name: self.game_data.talents[tdef.key].name,
					image: self.game_data.talents[tdef.key].image,
					base: tdef.val.base,
					max: tdef.val.max,
					every: tdef.val.every,
					last: tdef.val.last,
				});
			}
			return new Handlebars.SafeString(self.template("entity-field-resolver-talents", {env:env, talents:talents}));
		});
		Handlebars.registerHelper('entitySustainsAtBirth', function(env, field, options) {
			let checked = false;
			// console.log("env", env);
			let path = env[LUADATA_PATH](null, true);
			if (field) {
				self.listed_fields[self.encodePath(path, field)] = true;
				checked = true;
			}
			return new Handlebars.SafeString(self.template("entity-field-resolver-sustains_at_birth", {env:env, path:path, checked:checked}));
		});
		Handlebars.registerHelper('entityNumericFields', function(env, options) {
			let ret = "";
			let tosort = [];
			for(let i of env) {
				if (typeof i.key == "number") {
					let path = env[LUADATA_PATH](i.key, true);
					let epath = self.encodePath(path);
					if (!self.listed_fields[epath]) {
						i.env = env;
						tosort.push(i);
					}
				}
			}
			tosort.sort((a, b) => a.key < b.key ? -1 : (a.key > b.key ? 1 : 0));
			for (let i of tosort) ret = ret + options.fn(i);
			return ret;
		});
		Handlebars.registerHelper('entityRemainingFields', function(env, options) {
			let ret = "";
			let tosort = [];
			for(let i of env) {
				let path = env[LUADATA_PATH](i.key, true);
				let epath = self.encodePath(path);
				if (!self.listed_fields[epath]) {
					// console.log(epath, i);
					i.env = env;
					tosort.push(i);
				}
			}
			tosort.sort((a, b) => a.key < b.key ? -1 : (a.key > b.key ? 1 : 0));
			for (let i of tosort) ret = ret + options.fn(i);
			return ret;
		});
		Handlebars.registerHelper('findResolver', function(env, resolverkind, options) {
			let ret = "";
			for (let e of env) {
				if (e.type == "resolver") {
					if (e.val.__resolver == resolverkind) {
						e.env = env;
						ret += options.fn(e);
					}
				}
			}
			if (ret == "") {
				return options.inverse({env:env});
			}
			return ret;
		});

		/*************************************************************************************
		 ** Any custom fields goes there or in overloading methods in subclasses
		 *************************************************************************************/
		for (let p of ["poison_immune", "disease_immune", "cut_immune", "confusion_immune", "blind_immune", "silence_immune", "disarm_immune", "pin_immune", "stun_immune", "sleep_immune", "fear_immune", "knockback_immune", "stone_immune", "instakill_immune", "anomaly_immune", "teleport_immune"]) {
			self.on_field_tpl[p] = "entity-field-percent";
		}

		/*************************************************************************************
		 ** Any custom fields goes there or in overloading methods in subclasses
		 *************************************************************************************/
		self.on_field_custom.typesubtype = (path, status, type, name, env, field) => {
			let tpath = env[LUADATA_PATH]("type", true);
			let tstatus = env[LUADATA_STATUS]("type");
			let ttype = env[LUADATA_TYPE]("type");
			let spath = env[LUADATA_PATH]("subtype", true);
			let sstatus = env[LUADATA_STATUS]("subtype");
			let stype = env[LUADATA_TYPE]("subtype");

			self.listed_fields[self.encodePath(tpath)] = true;
			self.listed_fields[self.encodePath(spath)] = true;
			return self.template("entity-field-typesubtype", {
				name:name, 
				tpath:self.encodePath(tpath), tstatus:tstatus, ttype:ttype, tfield:env["type"],
				spath:self.encodePath(spath), sstatus:sstatus, stype:stype, sfield:env["subtype"],
			})
		}
		
		/*************************************************************************************
		 ** The edit methods
		 *************************************************************************************/
		$(document).on('click', 'span.field-data-editable[data-type=string]', function(){ self.editBasic('string', $(this)); });
		$(document).on('click', 'span.field-data-editable[data-type=damagetype]', function(){ self.editBasic('damagetype', $(this)); });
		$(document).on('click', 'span.field-data-editable[data-type=number]', function(){ self.editBasic('number', $(this)); });
		$(document).on('change', 'span.field-data-editable[data-type=boolean]', function(){ self.editBool($(this)); });
		$(document).on('click', 'div.entity-field-talent', function(){ self.editTalents($(this)); });
		$(document).on('change', 'span.field-name-long[data-type=sustains_at_birth]', function(){ self.editSustainsAtBirth($(this)); });
	}

	reloadData(path) {
		setTimeout(()=>this.loadEntity(path[0]), 0);
	}

	editBasic(kind, elem) {
		let self = this;
		let path = self.decodePath(elem.attr("data-path"));
		// console.log("editBasic: " + path);
		
		let convert = (v) => v;
		let filtercheck = (v) => true;
		if (kind == "number") {
			convert = (v) => parseFloat(v);
			filtercheck = (v) => {
				if (parseFloat(v) === Number(v)) return true;
				self.statusBar("Trying to set a non-number in a number field!");
				return false;
			};
		} else if (kind == "damagetype") {
			convert = (v) => {return { __damage_type: v }};
		}

		let clear_edit = function() {
			elem.removeClass('hide');
			elem.next().addClass('hide').find("input,select,textarea").off('focus').off('blur');
			self.reloadData(path);
		};
		let set_value = function(v) {
			if (filtercheck(v)) {
				self.ld.set(path, convert(v));
				elem.text(v);
			}
		};

		if (!elem.parent('div.entity-field-long')) elem.addClass('hide');
		elem.next().removeClass('hide').find("input,select,textarea").focus().blur(function(){
			set_value($(this).val());
			clear_edit();
		}).keyup(function(event){
			if (event.shiftKey) return;
			if (event.keyCode == 13) {
				set_value($(this).val());				
				clear_edit();
			} else if (event.keyCode == 27) {
				clear_edit();
			}
		}).val(self.ld.getFull(...path));
	}

	editPercent(elem) {
		if (elem.hasClass('hide')) return;

		let self = this;
		let path = self.decodePath(elem.attr("data-path"));
		
		elem.addClass('hide');
		var handle = elem.next().removeClass('hide').find("div.percent-slider").find(".te4-custom-slider-handle");
		elem.next().removeClass('hide').find("div.percent-slider").slider({
			min: 0, max: 100, value: parseFloat(self.ld.getFull(...path) * 100),
			create: function() { handle.text($(this).slider("value") + "%"); },
			slide: function(event, ui) { handle.text(ui.value + "%"); },
			stop: function(event, ui) { self.ld.set(path, parseFloat(ui.value) / 100); },
		});
	}

	editBool(elem) {
		let self = this;
		let path = self.decodePath(elem.attr("data-path"));
		
		if (elem.find("input").prop('checked')) self.ld.set(path, true);
		else self.ld.set(path, false);
		self.reloadData(path);
	}

	editSustainsAtBirth(elem) {
		let self = this;
		let path = self.decodePath(elem.attr("data-path"));
		let env = self.pd[path[0]];

		if (elem.find("input").prop('checked')) {
			// Insert at the end because it must always be after talents
			self.ld.tableInsert(path, null, {__resolver: 'sustains_at_birth'});
			self.ld.dumpData([path[0]]);
		} else {
			let res = self.findResolver(env, 'sustains_at_birth');
			self.ld.tableRemove(path, res.key);
			self.ld.dumpData([path[0]]);
		}
		self.reloadData(path);
	}

	editTalents(elem) {
		let self = this;
		let cpath = elem.attr("data-path");
		let path = self.decodePath(cpath);
		let tdef = self.ld.asProxyFull(path);
		let tid = path[path.length-1];

		$("<div>").html(self.template('entity-field-resolver-talents-editor', {
			env: self.ld.asProxyFull([path[0]]),
			id: tid,
			path: path,
			name: self.game_data.talents[tid].name,
			image: self.game_data.talents[tid].image,
			base: tdef.base,
			max: tdef.max,
			every: tdef.every,
			last: tdef.last,
		})).find('div.dialog-base').dialog({
			modal: true,
			dialogClass: 'te4-dialog',
		});
	}
}
