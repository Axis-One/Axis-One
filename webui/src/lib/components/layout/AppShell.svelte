<script lang="ts">
	import { page } from '$app/stores';
	import Logo from '$lib/components/brand/Logo.svelte';

	const navLinks = [
		{ href: '/', label: 'Chat', description: 'Converse with the active model', icon: '💬' },
		{ href: '/settings', label: 'Models & OTA', description: 'Load models, OTA + API keys', icon: '🧠' },
		{ href: '/logs', label: 'Logs', description: 'Inspect runtime output', icon: '📜' }
	];

	$: pathname = $page.url.pathname;
</script>

<div class="app-shell">
	<aside class="sidebar">
		<Logo />
		<nav class="nav-links">
			{#each navLinks as nav}
				<a
					class="nav-link {pathname === nav.href || (nav.href !== '/' && pathname.startsWith(nav.href))
						? 'active'
						: ''}"
					href={nav.href}
				>
					<span aria-hidden="true">{nav.icon}</span>
					<div>
						<div>{nav.label}</div>
						<small>{nav.description}</small>
					</div>
				</a>
			{/each}
		</nav>
		<footer>
			<div>Open WebUI shell</div>
			<small>Demo mode · {new Date().getFullYear()}</small>
		</footer>
	</aside>
	<div class="main-panel">
		<slot />
	</div>
</div>
