<script lang="ts">
	export let compact = false;
</script>

<div class="logo" data-compact={compact}>
	<div class="mark">AO</div>
	{#if !compact}
		<div class="stack">
			<span class="title">Axis One</span>
			<span class="subtitle">Appliance Admin</span>
		</div>
	{/if}
</div>

<style>
	.logo {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		font-weight: 600;
		color: var(--text);
	}

	.logo .mark {
		width: 44px;
		height: 44px;
		border-radius: 14px;
		background: linear-gradient(135deg, #22d3ee, #3b82f6);
		display: grid;
		place-items: center;
		color: #020617;
		font-weight: 700;
		letter-spacing: 0.05em;
	}

	.logo .stack {
		display: flex;
		flex-direction: column;
		line-height: 1.05;
	}

	.logo .title {
		font-size: 1.1rem;
	}

	.logo .subtitle {
		font-size: 0.75rem;
		color: var(--text-muted);
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}
</style>
