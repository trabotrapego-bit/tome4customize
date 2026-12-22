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

const lua      = fengari.lua;
const lauxlib  = fengari.lauxlib;
const lualib   = fengari.lualib;

const LUADATA_TYPE = Symbol("TYPE");
const LUADATA_PATH = Symbol("PATH");
const LUADATA_STATUS = Symbol("STATUS");

class LuaData {
	constructor() {	
		this.TYPE = LUADATA_TYPE;
		this.PATH = LUADATA_PATH;
		this.STATUS = LUADATA_STATUS;
		this.L = lauxlib.luaL_newstate();
		let L = this.L;
		lualib.luaL_openlibs(L);
		lauxlib.luaL_dostring(L, lua.to_luastring($('#LuaDataInit').text()));
	}

	load(datastring, is_entities) {
		let L = this.L;
		if (is_entities) {
			let oldtop = lua.lua_gettop(L);
			lua.lua_getglobal(L, lua.to_luastring("load_entities"));
			lua.lua_pushstring(L, lua.to_luastring(datastring));
			lua.lua_pushstring(L, lua.to_luastring(is_entities));
			lua.lua_call(L, 2, 0);
			lua.lua_settop(L, oldtop);
		} else {
			let oldtop = lua.lua_gettop(L);
			lua.lua_getglobal(L, lua.to_luastring("load_data"));
			lua.lua_pushstring(L, lua.to_luastring(datastring));
			lua.lua_call(L, 1, 0);
			lua.lua_settop(L, oldtop);
		}
	}

	handleArgs(...args) {
		let L = this.L;
		let nb = 0;
		for (let v of args) {
			// console.log("--param: " + typeof v + ' => ' + v);
			switch (typeof v) {
				case 'object': nb += this.handleArgs(...v); break;
				case 'string': nb++; lua.lua_pushstring(L, lua.to_luastring(v)); break;
				case 'number': nb++; lua.lua_pushnumber(L, v); break;
				default: console.log("ERROR UNSUPPORTED PATH ARGUMENT: "+typeof v); return;
			}			
		}
		return nb;
	}

	// Returns a list of simple keys for this path
	listKeys(...args) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("list_keys"));
		let nb_args = this.handleArgs(...args);
		lua.lua_call(L, nb_args, 1);
		lua.lua_pushnil(L);
		let list = [];
		while (lua.lua_next(L, -2)) {
			let tv = lua.to_jsstring(lua.lua_typename(L, lua.lua_type(L, -1)));
			switch (tv) {
				case 'string': list.push(lua.to_jsstring(lua.lua_tostring(L, -1))); break;
				case 'number': list.push(lua.lua_tonumber(L, -1)); break;
				default: console.log("ERROR UNSUPPORTED RETURN ARGUMENT: "+tv); return;
			}
			lua.lua_pop(L, 1);
		}
		lua.lua_settop(L, oldtop);
		return list;
	}
	
	listKeysFull(...args) {
		args.unshift("__fullentities");
		return this.listKeys(...args);
	}

	// Returns a list of paths to the entries in thie path
	listPathKeys(...args) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("list_keys"));
		let nb_args = this.handleArgs(...args);
		lua.lua_call(L, nb_args, 1);
		lua.lua_pushnil(L);
		let list = [];
		while (lua.lua_next(L, -2)) {
			let tv = lua.to_jsstring(lua.lua_typename(L, lua.lua_type(L, -1)));
			let path = [];
			path.push(...args);
			switch (tv) {
				case 'string': path.push(lua.to_jsstring(lua.lua_tostring(L, -1))); list.push(path); break;
				case 'number': path.push(lua.lua_tonumber(L, -1)); list.push(path); break;
				default: console.log("ERROR UNSUPPORTED RETURN ARGUMENT: "+tv); return;
			}
			lua.lua_pop(L, 1);
		}
		lua.lua_settop(L, oldtop);
		return list;
	}

	// For debug
	dumpData(path) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("dumpData"));
		let nb_args = this.handleArgs(...path);
		lua.lua_call(L, nb_args, 0);
		lua.lua_settop(L, oldtop);
	}

	// Get the value of a path
	get(...args) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("get"));
		let nb_args = this.handleArgs(...args);
		lua.lua_call(L, nb_args, 1);

		let res = null;
		let tv = lua.to_jsstring(lua.lua_typename(L, lua.lua_type(L, -1)));
		switch (tv) {
			case 'string': res = lua.to_jsstring(lua.lua_tostring(L, -1)); break;
			case 'number': res = lua.lua_tonumber(L, -1); break;
			case 'boolean': res = lua.lua_toboolean(L, -1); break;
			case 'table': res = args; break;
			case 'nil': res = null; break;
			default: console.log("ERROR UNSUPPORTED RETURN ARGUMENT: "+tv); return;
		}
		lua.lua_settop(L, oldtop);
		return res;
	}

	set(path, v) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("set"));
		switch (v==null ? 'null' : typeof v) {
			case 'string': lua.lua_pushstring(L, lua.to_luastring(v)); break;
			case 'number': lua.lua_pushnumber(L, v); break;
			case 'boolean': lua.lua_pushboolean(L, v); break;
			case 'object': lua.lua_newtable(L); break;
			case 'null': lua.lua_pushnil(L); break;
			default: console.log("ERROR UNSUPPORTED PATH ARGUMENT: "+typeof v); return;
		}			
		let nb_args = this.handleArgs(...path);
		lua.lua_call(L, nb_args + 1, 0);
		lua.lua_settop(L, oldtop);

		// If we had a table, we need to recursively define all of it
		if (typeof v == 'object') {
			for (let [tk, tv] of objectEntries(v)) {
				this.set([...path, tk], tv);
			}
		}
		this.dumpData(path);
	}

	tableInsert(path, k, v) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("tableInsert"));
		switch (k==null ? 'null' : typeof k) {
			case 'number': lua.lua_pushnumber(L, k); break;
			case 'null': lua.lua_pushnil(L); break;
			default: console.log("ERROR UNSUPPORTED PATH ARGUMENT: "+typeof k); return;
		}			
		switch (v==null ? 'null' : typeof v) {
			case 'string': lua.lua_pushstring(L, lua.to_luastring(v)); break;
			case 'number': lua.lua_pushnumber(L, v); break;
			case 'boolean': lua.lua_pushboolean(L, v); break;
			case 'object': lua.lua_newtable(L); break;
			case 'null': lua.lua_pushnil(L); break;
			default: console.log("ERROR UNSUPPORTED PATH ARGUMENT: "+typeof v); return;
		}			
		let nb_args = this.handleArgs(...path);
		lua.lua_call(L, nb_args + 2, 1);
		let rkey = lua.lua_tonumber(L, -1);
		lua.lua_settop(L, oldtop);

		// If we had a table, we need to recursively define all of it
		if (typeof v == 'object') {
			let vpath = [...path, rkey];
			for (let [tk, tv] of objectEntries(v)) {
				this.set([...vpath, tk], tv);
			}
		}

		return rkey;
	}

	tableRemove(path, k) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("tableRemove"));
		switch (k==null ? 'null' : typeof k) {
			case 'number': lua.lua_pushnumber(L, k); break;
			case 'null': lua.lua_pushnil(L); break;
			default: console.log("ERROR UNSUPPORTED PATH ARGUMENT: "+typeof k); return;
		}			
		let nb_args = this.handleArgs(...path);
		lua.lua_call(L, nb_args + 1, 0);
		lua.lua_settop(L, oldtop);
	}

	getStatus(...args) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("getStatus"));
		let nb_args = this.handleArgs(...args);
		lua.lua_call(L, nb_args, 1);
		let res = lua.to_jsstring(lua.lua_tostring(L, -1));
		lua.lua_settop(L, oldtop);
		return res;
	}

	getType(...args) {
		let L = this.L;
		let oldtop = lua.lua_gettop(L);
		lua.lua_getglobal(L, lua.to_luastring("getType"));
		let nb_args = this.handleArgs(...args);
		lua.lua_call(L, nb_args, 1);
		let res = lua.to_jsstring(lua.lua_tostring(L, -1));
		lua.lua_settop(L, oldtop);
		return res;
	}

	getFull(...args) {
		args.unshift("__fullentities");
		return this.get(...args);
	}

	flattenPath(into, path) {
		for (let p of path) {
			if (typeof p == 'object') {
				this.flattenPath(into, p);
			} else {
				into.push(p);
			}
		}
	}

	asProxy(...bpath) {
		let path = [];
		this.flattenPath(path, bpath);
		let self = this;
		let p = new Proxy(self, {
			get(target, key) {
				if (key === Symbol.iterator) {
					let list = self.listKeys(path);
					let res = [];
					for (let k of list) {
						let v = self.get(path, k);
						if (typeof v == 'object' && v != null) {
							v = self.asProxy(...v);
						}
						res.push({key:k, val:v, type:self.getType(path, k)});
					}
					// console.log(res);
           				return res[Symbol.iterator].bind(res);
           			} else if (key == self.TYPE) {
					return function(nk) {
						return self.getType(path, nk);
					};
           			} else if (key == self.STATUS) {
					return function(nk) {
						return self.getStatus(path, nk);
					};
           			} else if (key == self.PATH) {
					return function(nk, ignoreroots) {
						let np = [];
						if (!nk) np = [...path]
						else self.flattenPath(np, [...path, nk]);
						if (ignoreroots) {
							if (np[0] == "__fullentities") np.shift();
							else if (np[0] == "__baseentities") np.shift();
						}
						return np;
					};
				}

				if (parseFloat(key) === Number(key)) key = parseFloat(key);
				let r = self.get(path, key);
				// console.log("___proxy get__: "+key+" => "+r+" ("+typeof r+")");
				if (typeof r == 'object' && r != null) {
					return self.asProxy(...r);
				} else {
					return r;
				}
			}
		});
		return p;
	}

	asProxyFull(...path) {
		path.unshift("__fullentities");
		return this.asProxy(...path);
	}
}
