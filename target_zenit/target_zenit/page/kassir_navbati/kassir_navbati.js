// Kassir navbati — 4-dizayn: kassirning ijro ekrani.
// Butun UI umumiy yadroda (kassir_core.js) — budjet panelining «Kassir»
// bo'limi ham xuddi shu yadroni chizadi.

// {% include "target_zenit/target_zenit/page/kassir_navbati/kassir_core.js" %}

frappe.pages["kassir-navbati"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Kassir navbati"),
		single_column: true,
	});

	const $joy = $('<div class="kn-wrap"></div>').appendTo(page.main);
	wrapper.kassir_navbati_yukla = window.tz_kassir_mount($joy, { panelda: false }).yukla;
};

frappe.pages["kassir-navbati"].on_page_show = function (wrapper) {
	if (wrapper.kassir_navbati_yukla) wrapper.kassir_navbati_yukla();
};
