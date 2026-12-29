/* What smoke.py looks at: built for every architecture of the plugin, without a C library. */
extern int puts(const char *);

const char *greeting = "Hello from OpenManager";

__attribute__((noinline)) int om_add(int a, int b) {
	return a * 3 + b;
}

int om_sum(const int *values, int count) {
	int total = 0;
	for (int i = 0; i < count; i++) {
		total = om_add (total, values[i]);
	}
	if (total > 1000) {
		puts (greeting);
	}
	return total;
}
