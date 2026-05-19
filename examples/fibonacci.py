class Fibonacci:
    def __init__(self, limit):
        self.limit = limit
        self.cache = {}

    def compute(self, n):
        if n in self.cache:
            return self.cache[n]
        if n <= 1:
            return n
        result = self.compute(n - 1) + self.compute(n - 2)
        self.cache[n] = result
        return result

    def sequence(self):
        return [self.compute(i) for i in range(self.limit)]


if __name__ == '__main__':
    fib = Fibonacci(10)
    print(fib.sequence())
