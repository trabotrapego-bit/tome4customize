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

String.prototype.capitalize = function() {
	return this.charAt(0).toUpperCase() + this.slice(1);
}

let cboxuids = 0;
let checkbox_fix = function(){
	let self = $(this);
	if (self.attr('data-cb-fixed')) return;
	if (self.parent().prop('tagName') == "LABEL") {
		let p = self.parent();
		self.detach();
		p.before(self);
	}
	if (!self.attr('id')) {
		self.attr('id', 'cboxuids'+cboxuids++);
	}
	let id = self.attr('id');
	self.attr('data-cb-fixed', 1);
	self.after("<label for='"+id+"'><span></span></label>");
};
// $.onCreate('input[type=checkbox]', checkbox_fix, true);
function checkboxFix() {
	$('input[type=checkbox]').each(checkbox_fix);
}

// WHY THE FRELL doesnt javascript have a default iterator for objects. Frelling stupid language
function* objectEntries(obj) {
	for (let key of Object.keys(obj)) {
		yield [key, obj[key]];
	}
}
