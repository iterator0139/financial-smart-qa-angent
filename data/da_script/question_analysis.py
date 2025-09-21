import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import jieba
import os # Added for directory creation

def load_questions(file_path):
    questions = []
    original_questions = [] # To store original questions for saving
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data = json.loads(line)
                questions.append(data['question'])
                original_questions.append(data['question']) # Save original
            except json.JSONDecodeError:
                print(f"Skipping invalid JSON line: {line.strip()}")
    return questions, original_questions

def segment_questions(questions):
    segmented_questions = []
    for q in questions:
        seg_list = jieba.cut(q)
        segmented_questions.append(" ".join(seg_list))
    return segmented_questions

def generate_cluster_typename(cluster_questions_segmented, num_top_words=3):
    """Generates a descriptive name for a cluster based on top TF-IDF terms."""
    if not cluster_questions_segmented:
        return "empty_cluster"
    
    try:
        vectorizer = TfidfVectorizer(max_features=100) # Limit features for typename generation
        X = vectorizer.fit_transform(cluster_questions_segmented)
        
        # Sum TF-IDF scores for each term across all documents in the cluster
        sum_tfidf = X.sum(axis=0)
        feature_names = vectorizer.get_feature_names_out()
        
        # Get indices of top N terms
        top_indices = sum_tfidf.argsort()[0, ::-1][0, :num_top_words].tolist()[0] # Corrected indexing

        # Ensure top_indices is a list of integers
        if isinstance(top_indices, int):
            top_indices = [top_indices]
        elif hasattr(top_indices, 'tolist'): # For numpy arrays
             top_indices = top_indices.tolist()


        typename = "_".join([feature_names[i] for i in top_indices if i < len(feature_names)])
        return typename if typename else f"cluster_top_{num_top_words}"
    except ValueError as e:
        # Handle cases where vocab is empty or too small
        print(f"Could not generate typename for a cluster: {e}")
        # Fallback: count words if TF-IDF fails (e.g. very few questions in cluster)
        all_words = " ".join(cluster_questions_segmented).split()
        if not all_words:
            return "empty_cluster_fallback"
        from collections import Counter
        word_counts = Counter(all_words)
        # Filter out very short words or common Chinese particles if needed
        # For simplicity, just taking most common for now
        top_words = [word for word, count in word_counts.most_common(num_top_words)]
        return "_".join(top_words) if top_words else f"cluster_fallback_{num_top_words}"


def cluster_questions(segmented_questions, original_questions, num_clusters=5):
    if not segmented_questions:
        print("No questions to cluster.")
        return {}, {}

    vectorizer = TfidfVectorizer()
    X = vectorizer.fit_transform(segmented_questions)

    kmeans = KMeans(n_clusters=num_clusters, random_state=42, n_init='auto')
    kmeans.fit(X)

    clusters_segmented = {}
    clusters_original = {}
    for i, label in enumerate(kmeans.labels_):
        if label not in clusters_segmented:
            clusters_segmented[label] = []
            clusters_original[label] = []
        clusters_segmented[label].append(segmented_questions[i])
        clusters_original[label].append(original_questions[i]) # Store original questions per cluster
    
    return clusters_segmented, clusters_original

if __name__ == "__main__":
    file_path = "bs_challenge_financial_14b_dataset/question.json"
    output_dir = "bs_challenge_financial_14b_dataset/cluster_output"

    # Create output directory if it doesn't exist
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created directory: {output_dir}")

    questions_to_segment, original_questions_for_saving = load_questions(file_path)
    
    if questions_to_segment:
        segmented_questions = segment_questions(questions_to_segment)
        
        num_clusters = 10 
        clusters_segmented, clusters_original = cluster_questions(segmented_questions, original_questions_for_saving, num_clusters=num_clusters)

        if clusters_segmented:
            for cluster_id in clusters_segmented.keys():
                questions_in_cluster_segmented = clusters_segmented[cluster_id]
                questions_in_cluster_original = clusters_original[cluster_id]

                # Generate type name for the cluster
                cluster_typename = generate_cluster_typename(questions_in_cluster_segmented, num_top_words=3)
                
                # Save questions in the cluster to a file
                file_name = f"{cluster_typename}_cluster_{cluster_id + 1}.txt"
                file_save_path = os.path.join(output_dir, file_name)
                
                with open(file_save_path, 'w', encoding='utf-8') as f_out:
                    for q_original in questions_in_cluster_original:
                        f_out.write(q_original + "\n")
                
                print(f"Cluster {cluster_id + 1} (Type: '{cluster_typename}'): {len(questions_in_cluster_original)} questions. Saved to '{file_save_path}'")
                print("-" * 20)