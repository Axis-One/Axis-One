<script lang="ts">
	export let label: string;
	export let value: string;
	export let subtext: string | null = null;
	export let accent: 'default' | 'success' | 'warning' = 'default';
</script>

<section class="card" data-accent={accent}>
	<h3>{label}</h3>
	<div class="value">{value}</div>
	{#if subtext}
		<div class="subtext">{subtext}</div>
	{/if}
</section>

<style>
	.card[data-accent='success'] {
		border-color: rgba(52, 211, 153, 0.4);
	}

	.card[data-accent='warning'] {
		border-color: rgba(250, 204, 21, 0.4);
	}
</style>
