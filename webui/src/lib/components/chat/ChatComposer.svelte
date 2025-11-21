<script lang="ts">
	import { createEventDispatcher } from 'svelte';

	export let disabled = false;

	const dispatch = createEventDispatcher<{ send: { content: string } }>();
	const suggestions = [
		'Generate a runtime health summary',
		'Load llama-3.2-70b and warm up cache',
		'Stage the latest OTA release'
	];

	let value = '';

	const emitSend = () => {
		const content = value.trim();
		if (!content) return;
		dispatch('send', { content });
		value = '';
	};

	const handleKeyDown = (event: KeyboardEvent) => {
		if (event.key === 'Enter' && !event.shiftKey) {
			event.preventDefault();
			emitSend();
		}
	};

	const setSuggestion = (text: string) => {
		value = text;
	};
</script>

<form class="composer" on:submit|preventDefault={emitSend}>
	<textarea
		bind:value
		on:keydown={handleKeyDown}
		placeholder="Send a prompt to the local model..."
		disabled={disabled}
	/>
	<div class="composer-actions">
		<div class="meta">
			<span>{value.length} characters</span>
		</div>
		<div class="toolbar">
			{#each suggestions as suggestion}
				<button type="button" class="btn btn-ghost" on:click={() => setSuggestion(suggestion)}>
					{suggestion}
				</button>
			{/each}
			<button class="btn btn-primary" type="submit" disabled={disabled}>
				Send
			</button>
		</div>
	</div>
</form>
