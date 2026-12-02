import numpy as np
import sys
# 89.05678179322965
# 89.39

class BNN_MNIST:

    def __init__(self, batch_size=64):
        self.batch_size = batch_size

        ## for sw
        self.sign = lambda x: float(1) if x>0 else float(-1)
        self.sign = np.vectorize(self.sign)

        self.quantize = lambda x: float(0) if x == 1 else float(1)
        self.quantize = np.vectorize(self.quantize)

        self.adj = lambda x: x*2-1
        self.adj = np.vectorize(self.adj, otypes=[float])
        self.model = np.load("weights/model.npy", allow_pickle=True).item()
        # print(model.keys)
        # dict_keys(['fc1w', 'fc2w', 'fc3w'])

        self.fc1w_q = self.sign(np.array(self.model['fc1w']))
        # (128, 784)
        self.fc2w_q = self.sign(np.array(self.model['fc2w']))
        # (64, 128)
        self.fc3w_q = self.sign(np.array(self.model['fc3w']))

        self.fc1w_qntz = self.quantize(self.fc1w_q)
        self.fc2w_qntz = self.quantize(self.fc2w_q)
        self.fc3w_qntz = self.quantize(self.fc3w_q)

    def feed_forward(self, input):
        """This BNN using normal MAC.

        :return:
        """
        X0_q = self.sign(self.adj(input))

        X1 = np.matmul(X0_q, self.fc1w_q.T)

        X1_q = self.sign(X1)

        X2 = np.matmul(X1_q, self.fc2w_q.T)

        X2_q = self.sign(X2)

        X3 = np.matmul(X2_q, self.fc3w_q.T)
        return X3

    def XNOR(self, a, b):
        if (a == b):
            return 1
        else:
            return 0

    def matmul_xnor(self, A, B):
        """This function calcualtes matrix multiplication between two vectors using XNOR.
        This function specifically designed for the current network size of 128, 64 and 10 neuron layers.

        :param A: The first quantized vector
        :param B: The second quantized  vector
        :return:
        """

        a, b = B.shape

        res = np.zeros(b)

        A1 = A.astype(int)
        B1 = B.astype(int)

        for x in range(b):
            cnt = 0
            for y in range(a):
                # cnt = cnt + A[0][y]*B[y][x]
                if a == 784:
                    cnt = cnt + self.XNOR(A1[0][y], B1[y][x])

                elif a == 128 or a == 64:
                    cnt = cnt + self.XNOR(A1[y], B1[y][x])  # XNOR

            res[x] = cnt
        return res


    def matmul_vs_xnormatmul(self):
        """ This is a toy example that demonstrates how to
        multiply two binary vectors using XNOR and popcount
        :return:
        """
        a = np.array([10, -10, -5, 9, -8, 2, 3, 1, -11])
        b = np.array([12, -18, -13, -13, -14, -15, 11, 12, 13])

        a = self.sign(a)
        b = self.sign(b)

        matmul_result = np.matmul(a, b)

        # XNOR matmul
        a = self.quantize(a)
        b = self.quantize(b)

        xnormatmul_sum = 0
        for x in range(len(a)):
            # Doing XNOR and popcount
            xnormatmul_sum = xnormatmul_sum + self.XNOR(a[x], b[x])

        print("Matmul result: {}, XNOR result: {}".
              format(matmul_result, 2*xnormatmul_sum-len(a)))

    def pack(self, A, n):
        """Helper function
        :param A:
        :param n:
        :return:
        """
        A_bit = np.array([0] * (n // 32), dtype=np.uint32)

        A_lin = np.reshape(A, (n,))

        for i in range(0, n, 32):
            A_bit[i // 32] = self.concat4(A_lin, i)

        return A_bit


    def quantize_scale(self, x):
        """Helper function
        :param x:
        :return:
        """

        if x == -1:
            return 1
        elif x == 1:
            return 0
    def concat4(self, li, point):
        """Helper function
        :param li:
        :param point:
        :return:
        """
        result = np.array([self.quantize_scale(li[point])], dtype=np.uint32)[0].astype(np.uint32)


        for k in range(1, 32):
            i = point + k
            result <<= 1
            result &= 0xFFFFFFFF
            result |= self.quantize_scale(li[i])
            result &= 0xFFFFFFFF
        return result.astype(np.uint32)

    def preprocessModel(self, X, y):
        """Helper function
        :param X:
        :param y:
        :return:
        """
        sample = 2
        numpydict = {"X": [], "y": []}

        X0_q = np.array([list(arr) + [1] * 16 for arr in X])

        X0_bit = self.pack(X0_q, X0_q.shape[0] * X0_q.shape[1])
        Y0 = y
        numpydict["X"].append(X0_bit)
        numpydict["y"].append(Y0)

        np.save('dataset/mnist-bit_sample{}.npy'.format(sample), numpydict, allow_pickle=True)


    def create_input(self, num_of_samples):
        """This function creates packed weights for a given number of samples.
        The created inputs are used for HLS tesbench.

        :param num_of_samples:
        :return:
        """

        mnist = np.load("dataset/mnist_test_data_original.npy", allow_pickle=True)
        X = mnist.item().get("data")
        y = mnist.item().get("label")

        X = np.reshape(X, (10000, 784))

        if num_of_samples == 0:
            num_of_samples = (len(X) // self.batch_size)

        numpydict = {"X": [], "y": []}

        for idx in range(num_of_samples):
            xs = X[self.batch_size * idx:self.batch_size * idx + self.batch_size]
            ys = y[self.batch_size * idx:self.batch_size * idx + self.batch_size]

            X0_q = self.sign(self.adj(xs))
            self.preprocessModel(X0_q, ys)

            X0_q = np.array([list(arr) + [1] * 16 for arr in X0_q])

            X0_bit = self.pack(X0_q, X0_q.shape[0] * X0_q.shape[1])
            Y0 = ys
            numpydict["X"].append(X0_bit)
            numpydict["y"].append(Y0)

        np.save('dataset/mnist-bit_sample{}.npy'.format(num_of_samples), numpydict, allow_pickle=True)



    def create_packed_weights(self):
        """Helper function: This function creates packed weights for HLS.

        :return:
        """

        fc1w_q = np.array([list(arr) + ([0] * 16) for arr in self.fc1w_qntz])
        fc1w_bit = self.pack(fc1w_q.T.T, fc1w_q.shape[0] * fc1w_q.shape[1])
        fc1w_bit = self.pack(fc1w_q, fc1w_q.shape[0] * fc1w_q.shape[1])

        fc2w_q = self.fc2w_qntz
        fc2w_bit = self.pack(fc2w_q, fc2w_q.shape[0] * fc2w_q.shape[1])

        fc3w_q = self.fc3w_qntz
        fc3w_bit = self.pack(fc3w_q, fc3w_q.shape[0] * fc3w_q.shape[1])

        np.savetxt('weights/layer1.txt', fc1w_bit)
        np.savetxt('weights/layer2.txt', fc2w_bit)
        np.savetxt('weights/layer3.txt', fc3w_bit)


        return fc1w_bit, fc2w_bit, fc3w_bit


    def write_to_file(self, w1, w2, w3):
        """ Helper function
        :param w1:
        :param w2:
        :param w3:
        :return:
        """
        # Writing to file
        with open("weights/layer1_c.txt", "w") as file1:
            # Writing data to a file
            for x in range(len(w1)):
                file1.writelines(str(w1[x])+",")

        with open("weights/layer2_c.txt", "w") as file1:
            # Writing data to a file
            for x in range(len(w2)):
                file1.writelines(str(w2[x])+",")

        with open("weights/layer3_c.txt", "w") as file1:
            # Writing data to a file
            for x in range(len(w3)):
                file1.writelines(str(w3[x])+",")

    def hlscode(self):
        """This is a reference implementation for HLS.
        Intentionally, left empty so that students implement the HLS ref design.

        :return:
        """

        print("Done")


    def feed_forward_quantized(self, input):
        """This function does BNN. Uses XNOR.

        :param input: MNIST sample input
        :return:
        """
        # layer 1
        X0_input = self.quantize(self.sign(self.adj(input)))
        layer1_output = self.matmul_xnor(X0_input, self.fc1w_qntz.T)
        layer1_activations = (layer1_output * 2 - 784)

        # layer 2
        layer2_input = self.sign(layer1_activations)
        layer2_quantized = self.quantize(layer2_input)
        layer2_output = self.matmul_xnor(layer2_quantized, self.fc2w_qntz.T)
        layer2_activations = (layer2_output * 2 - 128)

        # layer 3
        layer3_input = self.sign(layer2_activations)
        layer3_quantized = self.quantize(layer3_input)
        layer3_output = self.matmul_xnor(layer3_quantized, self.fc3w_qntz.T)

        final_output = (layer3_output * 2 - 64)
        A = np.array([final_output], np.int32)

        return A


    def visualize(self, data, true_label, predicated_label):
        """This function prints image, true label and predicted label.

        :param data:
        :param true_label:
        :param predicated_label:
        :return:
        """
        # Visualization
        import matplotlib.pyplot as plt

        # Import the matplotlib.pyplot module for visualization purposes

        plt.imshow(data, cmap='gray')
        # Display the image at index 0 from the train_data dataset using imshow()
        # The cmap='gray' argument specifies that the image should be displayed in grayscale

        plt.title("true label: {}, predicted label :{}".format(true_label, predicated_label))
        # Set the title of the plot to the label/target corresponding to the image at index 0
        # The '%i' is a placeholder that will be replaced by the value of train_data.targets[0]

        plt.show()
        # Display the plot

    def run_test_visalize(self, num_samples):
        """This function is for debugging. Used for visualizing
        the input (MNIST image), the predicted output and the true output.

        :return:
        """


        mnist = np.load("dataset/mnist_test_data_original.npy", allow_pickle=True)
        X = mnist.item().get("data")
        y = mnist.item().get("label")

        # self.visualize(X[0], y[0], y[0])
        X = np.reshape(X, (10000, 784))
        print(X.shape)


        for idx in range(num_samples):
            xs = X[idx]
            ys = y[idx]
            outputs = self.feed_forward(xs)
            xs_plot = np.reshape(xs, (28, 28))
            self.visualize(xs_plot, ys, np.argmax(outputs))

    def run_test(self, use_normal_mac=False):
        """This function is for testing

        :param use_normal_mac: Setting this parameter calls self.feed_forward (uses MAC),
        otherwise, it calls feed_forward_quantized which uses XNOR

        :return:
        """

        prediction = []

        i = 0

        mnist = np.load("dataset/mnist_test_data_original.npy", allow_pickle=True)
        X = mnist.item().get("data")
        y = mnist.item().get("label")

        # self.visualize(X[0], y[0], y[0])
        X = np.reshape(X, (10000, 784))
        print("The shape of the input: {}".format(X.shape))

        # mnist = np.load("dataset/mnist-original.npy", allow_pickle=True)
        # X = mnist.item().get("data").T
        # y = mnist.item().get("label")[0]

        if use_normal_mac is True:
            inference_function = self.feed_forward
        else:
            inference_function = self.feed_forward_quantized


        for idx in range(len(X) // self.batch_size):
        # for idx in range(10):
            xs = X[self.batch_size * idx:self.batch_size * idx + self.batch_size]
            ys = y[self.batch_size * idx:self.batch_size * idx + self.batch_size]

            # outputs = self.feed_forward(xs)
            # outputs = self.feed_forward_quantized(xs)
            outputs = inference_function(xs)


            for output, yk in zip(outputs, ys):
                prediction.append(np.argmax(output) == (yk))
            i += 1
            # print("{}th iter".format(idx))
            # print("Predicted: {}, True: {}".format(np.argmax(output), yk))


        score = np.mean(prediction) * 100
        # print(score)
        return score
    def pack_vector(self, values):
        """
        Pack one binary 0/1 vector into uint32 words.

        Bit convention matches concat4():
        element 0 is stored in bit 31 of word 0.
        """
        values = np.asarray(values, dtype=np.uint32).reshape(-1)

        if len(values) % 32 != 0:
            raise ValueError("Vector length must be divisible by 32.")

        packed = np.zeros(len(values) // 32, dtype=np.uint32)

        for word_index in range(len(packed)):
            word = np.uint32(0)

            for bit_index in range(32):
                word <<= np.uint32(1)
                word |= values[word_index * 32 + bit_index]

            packed[word_index] = word

        return packed


    def write_cpp_array(self, file_obj, name, array, c_type, values_per_line=8):
        """
        Write a NumPy array as a C++ static const array declaration.
        """
        array = np.asarray(array).reshape(-1)

        file_obj.write(
            "static const {} {}[{}] = {{\n".format(c_type,name,len(array))
        )

        for i, value in enumerate(array):
            if i % values_per_line == 0:
                file_obj.write("    ")

            file_obj.write(str(int(value)))

            if i != len(array) - 1:
                file_obj.write(", ")

            if i % values_per_line == values_per_line - 1:
                file_obj.write("\n")

        if len(array) % values_per_line != 0:
            file_obj.write("\n")

        file_obj.write("};\n\n")


    # def generate_golden_header(self, num_samples=3):
    def generate_golden_header(self, num_samples=3, sample_indices=None):
        """
        Generate ../hls/golden.h.

        The header contains:
          - packed model weights
          - packed MNIST inputs
          - Python-generated Layer 1 activations
          - Python-generated Layer 2 activations
          - Python-generated final logits
          - correct MNIST labels

        Run this method from the python folder after model.npy and
        mnist_test_data_original.npy are available.
        """

        # Load MNIST test data.
        mnist = np.load("dataset/mnist_test_data_original.npy", allow_pickle=True).item()

        X = mnist["data"]
        y = mnist["label"]

        X = np.reshape(X, (10000, 784))

        # Use the first num_samples MNIST test images

        # X = X[:num_samples]
        # y = y[:num_samples]

        # Modified code: allow specific MNIST test indexes from the command line.
        if sample_indices is None:
            sample_indices = list(range(num_samples))
        else:
            sample_indices = list(sample_indices)

        if len(sample_indices) == 0:
            raise ValueError("At least one MNIST sample index must be provided.")

        if any(index < 0 or index >= len(X) for index in sample_indices):
            raise IndexError("MNIST sample indexes must be between 0 and {}.".format(len(X) - 1))

        X = X[sample_indices]
        y = y[sample_indices]
        num_samples = len(sample_indices)

        # -------------------------------------------------------
        # Generate packed weights exactly as used by HLS.
        # -------------------------------------------------------

        # Layer 1 weights have 784 valid bits plus 16 zero-padding bits.
        fc1_padded = np.array([
            list(row) + [0] * 16
            for row in self.fc1w_qntz
        ], dtype=np.uint32)

        # fc1w_qntz shape: (128, 784)
        # Packed row-major: 128 rows x 25 words = 3200 words.
        w1_packed = self.pack_vector(fc1_padded.reshape(-1))

        # Layer 2: 64 rows x 128 bits = 64 rows x 4 words.
        w2_packed = self.pack_vector(self.fc2w_qntz.astype(np.uint32).reshape(-1))

        # Layer 3: 10 rows x 64 bits = 10 rows x 2 words.
        w3_packed = self.pack_vector(self.fc3w_qntz.astype(np.uint32).reshape(-1))

        # -------------------------------------------------------
        # Generate packed inputs and Python golden stages.
        # -------------------------------------------------------

        packed_inputs = []
        golden_layer1 = []
        golden_layer2 = []
        golden_final = []

        for sample in X:
            # Match feed_forward_quantized() input preprocessing.
            x0_signed = self.sign(self.adj(sample))
            x0_quantized = self.quantize(x0_signed).astype(np.uint32)

            # Add 16 padding bits. Padding is +1 before quantization,
            # therefore padding encodes to zero.
            x0_padded = np.concatenate((x0_quantized, np.zeros(16, dtype=np.uint32)))
            packed_inputs.append(self.pack_vector(x0_padded))

            # Layer 1 golden results.
            layer1_matches = self.matmul_xnor(x0_quantized.reshape(1, 784),self.fc1w_qntz.T)
            layer1_activations = (layer1_matches * 2 - 784).astype(np.int32)

            # Layer 2 golden results.
            layer2_quantized = self.quantize(self.sign(layer1_activations)).astype(np.uint32)
            layer2_matches = self.matmul_xnor(layer2_quantized,self.fc2w_qntz.T)
            layer2_activations = (layer2_matches * 2 - 128).astype(np.int32)

            # Layer 3 golden results.
            layer3_quantized = self.quantize(self.sign(layer2_activations)).astype(np.uint32)
            layer3_matches = self.matmul_xnor(layer3_quantized,self.fc3w_qntz.T)

            final_logits = (layer3_matches * 2 - 64).astype(np.int32)

            golden_layer1.append(layer1_activations)
            golden_layer2.append(layer2_activations)
            golden_final.append(final_logits)

        packed_inputs = np.asarray(packed_inputs,dtype=np.uint32)
        golden_layer1 = np.asarray(golden_layer1,dtype=np.int32)
        golden_layer2 = np.asarray(golden_layer2,dtype=np.int32)
        golden_final = np.asarray(golden_final,dtype=np.int32)

        # -------------------------------------------------------
        # Write hls/golden.h.
        # -------------------------------------------------------

        output_file = "../hls/golden.h"

        with open(output_file, "w") as file_obj:
            file_obj.write(
                "#ifndef GOLDEN_H\n"
                "#define GOLDEN_H\n\n"
            )

            file_obj.write(
                "// This file is generated by python/bnn_mnist.py.\n"
                "// Do not manually edit generated values.\n\n"
            )

            file_obj.write(
                "static const int NUM_GOLDEN_SAMPLES = {};\n"
                "static const int INPUT_WORDS = 25;\n"
                "static const int LAYER1_NEURONS = 128;\n"
                "static const int LAYER2_NEURONS = 64;\n"
                "static const int OUTPUT_NEURONS = 10;\n\n".format(
                    num_samples
                )
            )

            self.write_cpp_array(file_obj,"golden_w1",w1_packed,"unsigned int")
            self.write_cpp_array(file_obj,"golden_w2",w2_packed,"unsigned int")
            self.write_cpp_array(file_obj,"golden_w3",w3_packed,"unsigned int")
            self.write_cpp_array(file_obj,"golden_inputs",packed_inputs,"unsigned int")

            # Record the original MNIST test indexes used for these golden samples.
            self.write_cpp_array(file_obj,"golden_sample_indices",sample_indices,"int")
            self.write_cpp_array(file_obj,"golden_labels",y,"int")
            self.write_cpp_array(file_obj,"golden_layer1",golden_layer1,"int")
            self.write_cpp_array(file_obj,"golden_layer2",golden_layer2,"int")
            self.write_cpp_array(file_obj,"golden_outputs",golden_final,"int")

            file_obj.write("#endif\n")

        print("Generated:", output_file)
        print("Samples:", num_samples)
        print("Selected MNIST indexes:", sample_indices)
        print("Selected labels:", y.tolist())
        print("w1 words:", len(w1_packed))
        print("w2 words:", len(w2_packed))
        print("w3 words:", len(w3_packed))

        # Print the prediction and final logits for each selected sample.
        for sample_index, logits, label in zip(sample_indices, golden_final, y):
            predicted_label = int(np.argmax(logits))
            print("Sample index: {}, label: {}, predicted: {}, logits: {}".format(
                sample_index, int(label), predicted_label, logits.tolist()
            ))

if __name__ == "__main__":

    # run_option = 3
    run_option = 8
    bnn = BNN_MNIST(batch_size=1)

    if run_option == 1:
        print("Running BNN which uses XNOR")
        print("Accuracy:", bnn.run_test(use_normal_mac=False))
    elif  run_option == 2:
        print("Running BNN which uses MAC")
        print("Accuracy:", bnn.run_test(use_normal_mac=True))
    elif run_option == 3:
        print("Running BNN for HLS reference")
        bnn.hlscode()
    elif run_option == 4:
        print("Creating packed inputs")
        bnn.create_input(10)
    elif run_option == 5:
        print("Creating packed weights")
        bnn.create_packed_weights()
    elif run_option == 6:
        print("XNOR vector multiplication example")
        bnn.matmul_vs_xnormatmul()
    elif run_option == 7:
        print("BNN test")
        bnn.run_test_visalize(num_samples=3)

    elif run_option == 8:
        print("Generating hls/golden.h")
        
        
        # bnn.generate_golden_header(num_samples=3)
        
        # Modified code: provide test indexes after the script name.
        # Example: python bnn_mnist.py 12 45 99
        sample_indices = [int(arg) for arg in sys.argv[1:]] or [0, 1, 2]
        bnn.generate_golden_header(sample_indices=sample_indices)
    #
