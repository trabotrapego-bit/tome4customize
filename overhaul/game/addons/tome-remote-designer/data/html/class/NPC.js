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

class NPCEditor extends EntityEditor {
	constructor() {	
		super();
		
		Handlebars.registerHelper('npcImage', function() {
			if (this.image) return "/tome-images/shockbolt/npc/"+this.image;
			return "/tome-images/shockbolt/npc/"+((this.type ? this.type : "unknown")+"_"+(this.subtype ? this.subtype : "unknown")).toLowerCase().replace(/[^a-z0-9]/g, "_")+"_"+(this.name ? this.name : "unknown").toLowerCase().replace(/[^a-z0-9]/g, "_")+".png";
		});

		this.loadList();
	}

	loadList() {
		let self = this;
		let list = this.rawrpc('npc/loadlist');

		this.ld.load(list, "actor");

		this.templateIn(null, 'npc-editor', {list: this.pd});
		$('li[data-entity-loader]').on('click', function() { self.loadEntity($(this).attr('data-entity-id')); });

		this.setCurrentList(this.pd);
		this.loadEntity(2); // for easier test
	}

	loadEntity(id) {
		if (this.current_id == id) {
			$('a[data-entity-loader]').parent("li").removeClass('selected');
			$('.npc').html('');
			this.current_id = null;
		}
		
		let e = this.current_list[id];
		this.current_id = id;
		$('li[data-entity-loader]').removeClass('selected');
		$('li[data-entity-loader][data-entity-id='+id+']').addClass('selected');

		this.resetListedFields();
		this.templateIn('.npc', 'npc', e);
		this.onEntityLoad();
	}
}
