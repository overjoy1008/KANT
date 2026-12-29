#include <iostream>
using namespace std;

void swap(int& a, int& b) {
	a ^= b;
	b ^= a;
	a ^= b;
}

void swap_p(int* a, int* b) {
	*a ^= *b;
	*b ^= *a;
	*a ^= *b;
}

int main() {
	int x = 5, y = 7;
	swap(x,y);
	cout << x << " " << y << endl;

	swap_p(&x, &y);
	cout << x << " " << y << endl;

	return 0;

}
