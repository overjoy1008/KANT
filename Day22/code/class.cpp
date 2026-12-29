#include <iostream>
using namespace std;

int main() {
	int arr[5];
	int* pa = arr;
	int sum = 0;

	cout << "정수 5개: ";
	for (int i = 0; i < 5; i++) {
		cin >> *(pa+i);
		sum += *(pa+i);
	}

	cout <<"sum = " << sum << endl;

    return 0;
}
