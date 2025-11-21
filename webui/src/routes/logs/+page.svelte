<script lang="ts">
	import { logLines, refreshLogs } from '$lib/stores/mockData';

	const handleDownload = () => {
		const payload = $logLines
			.slice()
			.reverse()
			.map((line) => `[${line.timestamp}] ${line.level}: ${line.message}`)
			.join('\n');

		const blob = new Blob([payload], { type: 'text/plain' });
		const url = URL.createObjectURL(blob);
		const anchor = document.createElement('a');
		anchor.href = url;
		anchor.download = 'axis-one-demo.log';
		anchor.click();
		URL.revokeObjectURL(url);
	};
</script>

<section class="page-header">
	<div>
		<h1>Logs</h1>
		<p class="context">Inspect runtime output, OTA traces and registry events.</p>
	</div>
	<div class="toolbar">
		<button class="btn btn-secondary" type="button" on:click={refreshLogs}>
			Refresh
		</button>
		<button class="btn btn-primary" type="button" on:click={handleDownload}>
			Download
		</button>
	</div>
</section>

<section class="panel">
	<div class="panel-body log-viewer">
		{#each $logLines as line (line.id)}
			<div>
				<span>[{line.timestamp}]</span>
				<strong style="margin-left: 0.35rem">{line.level}</strong>
				<span style="margin-left: 0.35rem">{line.message}</span>
			</div>
		{/each}
	</div>
</section>
